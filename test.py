from fastapi.testclient import TestClient
from main import app
import json

client = TestClient(app)

print("--- Creating Users ---")
admin_user = {"username": "alice_admin", "role": "Admin"}
analyst_user = {"username": "bob_analyst", "role": "Analyst"}
viewer_user = {"username": "charlie_viewer", "role": "Viewer"}

client.post("/users/", json=admin_user)
client.post("/users/", json=analyst_user)
client.post("/users/", json=viewer_user)

admin_headers = {"X-Username": "alice_admin"}
analyst_headers = {"X-Username": "bob_analyst"}
viewer_headers = {"X-Username": "charlie_viewer"}

print("\n--- Admin Adding test data ---")
client.post("/entries/", json={"amount": 3000.0, "type": "income", "category": "salary", "date": "2026-03-01"}, headers=admin_headers)
client.post("/entries/", json={"amount": 500.0, "type": "income", "category": "freelance", "date": "2026-03-15"}, headers=admin_headers)
client.post("/entries/", json={"amount": 100.0, "type": "expense", "category": "food", "date": "2026-03-16"}, headers=admin_headers)

print("\n--- Viewer attempts to add data (Should Fail) ---")
res = client.post("/entries/", json={"amount": 50.0, "type": "expense", "category": "utilities", "date": "2026-03-20"}, headers=viewer_headers)
print("Viewer Post Status:", res.status_code) # Expected 403

print("\n--- Analyst attempts to view with filter (Should Pass) ---")
res = client.get("/entries/?category=food", headers=analyst_headers)
print("Analyst Filter Status:", res.status_code) # Expected 200

print("\n--- Viewer attempts to view with filter (Should Fail) ---")
res = client.get("/entries/?category=food", headers=viewer_headers)
print("Viewer Filter Status:", res.status_code) # Expected 403

print("\n--- Viewer Analytics Endpoint (Should Pass) ---")
response = client.get("/analytics/", headers=viewer_headers)
print("Viewer Analytics Status:", response.status_code)
# print(json.dumps(response.json(), indent=2))
