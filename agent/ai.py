import json
import os
from google.genai import types

class GeminiClient:
	def __init__(self):
		api_key = os.getenv("GEMINI_API_KEY")
		if not api_key:
			raise RuntimeError("GEMINI_API_KEY is not set.")
		try:
			from google import genai
		except Exception as exc:
			raise RuntimeError(
				"google-genai is not installed. Install it to use Gemini."
			) from exc
		self._client = genai.Client(api_key=api_key)
		self._model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

	def generate_plan(self, prompt, schema):
		instruction = {
			"role": "system",
			"content": (
				"You are a SQL agent for a Django ORM backend. "
				"Return ONLY JSON with an operation and parameters. "
				"Allowed operations: list_products, list_sales, sales_summary, "
				"top_products_by_revenue, sales_by_date_range. "
				"Never include code or SQL."
			),
		}
		payload = {
			"schema": schema,
			"user_prompt": prompt,
			"format": {
				"operation": "<string>",
				"params": "<object>",
			},
		}
		response = self._client.models.generate_content(
			model=self._model,
			contents=[instruction["content"], json.dumps(payload)],
			config=types.GenerateContentConfig(
               response_mime_type="application/json"
    ),
		)
		raw_text = response.text or ""
		return json.loads(response.text or "{}")