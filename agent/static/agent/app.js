const productForm = document.getElementById("product-form");
const saleForm = document.getElementById("sale-form");
const agentForm = document.getElementById("agent-form");
const agentOutput = document.getElementById("agent-output");

async function postJson(url, payload) {
  const response = await fetch(url, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify(payload),
  });
  const data = await response.json();
  if (!response.ok) {
    throw new Error(data.error || "Request failed");
  }
  return data;
}

productForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const formData = new FormData(productForm);
  const payload = Object.fromEntries(formData.entries());
  payload.price = Number(payload.price);
  try {
    const data = await postJson("/api/products", payload);
    alert(`Created product with id ${data.id}`);
    productForm.reset();
  } catch (err) {
    alert(err.message);
  }
});

saleForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const formData = new FormData(saleForm);
  const payload = Object.fromEntries(formData.entries());
  payload.product_id = Number(payload.product_id);
  payload.quantity = Number(payload.quantity);
  payload.unit_price = Number(payload.unit_price);
  try {
    const data = await postJson("/api/sales", payload);
    alert(`Created sale with id ${data.id}`);
    saleForm.reset();
  } catch (err) {
    alert(err.message);
  }
});

agentForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const formData = new FormData(agentForm);
  const payload = Object.fromEntries(formData.entries());
  agentOutput.textContent = "Running query...";
  try {
    const data = await postJson("/api/sql-agent", payload);
    agentOutput.textContent = JSON.stringify(data, null, 2);
  } catch (err) {
    agentOutput.textContent = err.message;
  }
});
