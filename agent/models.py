from django.db import models


class Product(models.Model):
	name = models.CharField(max_length=200)
	sku = models.CharField(max_length=100, unique=True)
	price = models.DecimalField(max_digits=10, decimal_places=2)
	created_at = models.DateTimeField(auto_now_add=True)

	def __str__(self) -> str:
		return f"{self.name} ({self.sku})"


class Sale(models.Model):
	product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="sales")
	quantity = models.PositiveIntegerField()
	unit_price = models.DecimalField(max_digits=10, decimal_places=2)
	sold_at = models.DateTimeField()

	def __str__(self) -> str:
		return f"Sale {self.id} - {self.product.name}"

	@property
	def total_price(self):
		return self.quantity * self.unit_price
