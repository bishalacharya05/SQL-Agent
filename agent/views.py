import json

from django.db.models import DecimalField, ExpressionWrapper, F, Sum
from django.http import JsonResponse
from django.shortcuts import render
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from django.views.decorators.csrf import csrf_exempt

from .ai import GeminiClient
from .models import Product, Sale
from .schema import get_schema


def _parse_json(request):
	try:
		return json.loads(request.body.decode("utf-8"))
	except Exception:
		return None


def _json_error(message, status=400):
	return JsonResponse({"error": message}, status=status)


def _parse_datetime_value(value):
	if not value:
		return None
	parsed = parse_datetime(value)
	if not parsed:
		return None
	if timezone.is_naive(parsed):
		return timezone.make_aware(parsed, timezone.get_current_timezone())
	return parsed


def index(request):
	return render(request, "agent/index.html")


@csrf_exempt
def create_product(request):
	if request.method != "POST":
		return _json_error("POST required", status=405)
	payload = _parse_json(request)
	if not payload:
		return _json_error("Invalid JSON")
	name = payload.get("name")
	sku = payload.get("sku")
	price = payload.get("price")
	if not all([name, sku, price]):
		return _json_error("name, sku, and price are required")
	product = Product.objects.create(name=name, sku=sku, price=price)
	return JsonResponse(
		{
			"id": product.id,
			"name": product.name,
			"sku": product.sku,
			"price": str(product.price),
		},
		status=201,
	)


@csrf_exempt
def create_sale(request):
	if request.method != "POST":
		return _json_error("POST required", status=405)
	payload = _parse_json(request)
	if not payload:
		return _json_error("Invalid JSON")
	product_id = payload.get("product_id")
	quantity = payload.get("quantity")
	unit_price = payload.get("unit_price")
	sold_at = payload.get("sold_at")
	if not all([product_id, quantity, unit_price, sold_at]):
		return _json_error("product_id, quantity, unit_price, sold_at are required")
	sold_at_value = _parse_datetime_value(sold_at)
	if not sold_at_value:
		return _json_error("sold_at must be ISO datetime")
	try:
		product = Product.objects.get(id=product_id)
	except Product.DoesNotExist:
		return _json_error("Product not found", status=404)
	sale = Sale.objects.create(
		product=product,
		quantity=quantity,
		unit_price=unit_price,
		sold_at=sold_at_value,
	)
	return JsonResponse(
		{
			"id": sale.id,
			"product_id": sale.product_id,
			"quantity": sale.quantity,
			"unit_price": str(sale.unit_price),
			"sold_at": sale.sold_at.isoformat(),
			"total_price": str(sale.total_price),
		},
		status=201,
	)


@csrf_exempt
def sql_agent(request):
	if request.method != "POST":
		return _json_error("POST required", status=405)
	payload = _parse_json(request)
	if not payload or not payload.get("prompt"):
		return _json_error("prompt is required")

	schema = get_schema()
	client = GeminiClient()
	plan = client.generate_plan(payload["prompt"], schema)

	operation = plan.get("operation")
	params = plan.get("params", {})
	if not operation:
		return _json_error("No operation returned by model", status=500)

	if operation == "list_products":
		query = Product.objects.all()
		name_contains = params.get("name_contains")
		min_price = params.get("min_price")
		max_price = params.get("max_price")
		limit = params.get("limit", 50)
		if name_contains:
			query = query.filter(name__icontains=name_contains)
		if min_price is not None:
			query = query.filter(price__gte=min_price)
		if max_price is not None:
			query = query.filter(price__lte=max_price)
		rows = [
			{
				"id": product.id,
				"name": product.name,
				"sku": product.sku,
				"price": str(product.price),
			}
			for product in query[:limit]
		]
		return JsonResponse({"operation": operation, "data": rows})

	if operation == "list_sales":
		query = Sale.objects.select_related("product")
		product_name = params.get("product_name")
		start_date = _parse_datetime_value(params.get("start_date"))
		end_date = _parse_datetime_value(params.get("end_date"))
		limit = params.get("limit", 50)
		if product_name:
			query = query.filter(product__name__icontains=product_name)
		if start_date:
			query = query.filter(sold_at__gte=start_date)
		if end_date:
			query = query.filter(sold_at__lte=end_date)
		rows = [
			{
				"id": sale.id,
				"product": sale.product.name,
				"quantity": sale.quantity,
				"unit_price": str(sale.unit_price),
				"sold_at": sale.sold_at.isoformat(),
				"total_price": str(sale.total_price),
			}
			for sale in query[:limit]
		]
		return JsonResponse({"operation": operation, "data": rows})

	if operation == "sales_summary":
		query = Sale.objects.all()
		start_date = _parse_datetime_value(params.get("start_date"))
		end_date = _parse_datetime_value(params.get("end_date"))
		if start_date:
			query = query.filter(sold_at__gte=start_date)
		if end_date:
			query = query.filter(sold_at__lte=end_date)
		revenue_expr = ExpressionWrapper(
			F("quantity") * F("unit_price"), output_field=DecimalField(max_digits=12, decimal_places=2)
		)
		totals = query.aggregate(
			total_sales=Sum("quantity"),
			total_revenue=Sum(revenue_expr),
		)
		return JsonResponse(
			{
				"operation": operation,
				"data": {
					"total_sales": totals["total_sales"] or 0,
					"total_revenue": str(totals["total_revenue"] or 0),
				},
			}
		)

	if operation == "top_products_by_revenue":
		start_date = _parse_datetime_value(params.get("start_date"))
		end_date = _parse_datetime_value(params.get("end_date"))
		limit = params.get("limit", 5)
		query = Sale.objects.select_related("product")
		if start_date:
			query = query.filter(sold_at__gte=start_date)
		if end_date:
			query = query.filter(sold_at__lte=end_date)
		revenue_expr = ExpressionWrapper(
			F("quantity") * F("unit_price"), output_field=DecimalField(max_digits=12, decimal_places=2)
		)
		rows = (
			query.values("product__name")
			.annotate(revenue=Sum(revenue_expr))
			.order_by("-revenue")[:limit]
		)
		data = [
			{"product": row["product__name"], "revenue": str(row["revenue"] or 0)}
			for row in rows
		]
		return JsonResponse({"operation": operation, "data": data})

	if operation == "sales_by_date_range":
		start_date = _parse_datetime_value(params.get("start_date"))
		end_date = _parse_datetime_value(params.get("end_date"))
		query = Sale.objects.all()
		if start_date:
			query = query.filter(sold_at__gte=start_date)
		if end_date:
			query = query.filter(sold_at__lte=end_date)
		revenue_expr = ExpressionWrapper(
			F("quantity") * F("unit_price"), output_field=DecimalField(max_digits=12, decimal_places=2)
		)
		rows = (
			query.values("sold_at__date")
			.annotate(total_sales=Sum("quantity"), total_revenue=Sum(revenue_expr))
			.order_by("sold_at__date")
		)
		data = [
			{
				"date": row["sold_at__date"].isoformat() if row["sold_at__date"] else None,
				"total_sales": row["total_sales"] or 0,
				"total_revenue": str(row["total_revenue"] or 0),
			}
			for row in rows
		]
		return JsonResponse({"operation": operation, "data": data})

	return _json_error("Unsupported operation returned by model", status=400)
