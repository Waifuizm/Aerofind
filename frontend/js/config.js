// USE_MOCK: false  -> works without a backend (sample data in the browser)
// USE_MOCK: false -> calls the Flask API through the Nginx /api proxy
const CONFIG = { USE_MOCK: false, API_BASE: "/api" };
const CATEGORIES = ["Bag", "Electronics", "Documents", "Clothing", "Accessories", "Other"];
