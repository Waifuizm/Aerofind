async function request(path, options = {}) {
  const token = sessionStorage.getItem("token");
  const headers = { ...(options.headers || {}) };
  if (token) headers.Authorization = "Bearer " + token;
  const res = await fetch(CONFIG.API_BASE + path, { ...options, headers });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.error || "Request failed (" + res.status + ")");
  return data;
}
const json = (method, body) => ({ method, headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });

const realApi = {
  login: (c) => request("/login", json("POST", c)),
  stats: () => request("/stats"),
  list: (f = {}) => request("/items?" + new URLSearchParams(f)),
  get: (id) => request("/items/" + encodeURIComponent(id)),
  create: (formData) => request("/items", { method: "POST", body: formData }),
  setStatus: (id, status) => request("/items/" + encodeURIComponent(id), json("PUT", { status })),
  remove: (id) => request("/items/" + encodeURIComponent(id), { method: "DELETE" }),
};

const SAMPLE = [
  { id: 1, title: "Black backpack", category: "Bag", status: "lost", location: "Terminal 2, Gate B4", date: "2026-12-01", description: "Black backpack with a laptop sleeve.", contact: "passenger@example.com", image_url: "" },
  { id: 2, title: "Silver phone", category: "Electronics", status: "found", location: "Security checkpoint", date: "2026-12-02", description: "Phone in a clear case.", contact: "desk@example.com", image_url: "" },
];
let memory = SAMPLE;
function load() { try { return JSON.parse(localStorage.getItem("items")) || memory; } catch { return memory; } }
function save(items) {
  try { localStorage.setItem("items", JSON.stringify(items)); memory = items; }
  catch { throw new Error("Browser storage is full or blocked. Try a smaller photo."); }
}
const readFile = (file) => new Promise((ok, fail) => { const r = new FileReader(); r.onload = () => ok(r.result); r.onerror = fail; r.readAsDataURL(file); });

const mockApi = {
  async login() { return { token: "demo-token" }; },
  async stats() {
    const items = load(), count = (s) => items.filter((i) => i.status === s).length;
    return { total: items.length, lost: count("lost"), found: count("found"), returned: count("returned") };
  },
  async list(f = {}) {
    const q = (f.q || "").toLowerCase();
    return load().filter((i) =>
      (!f.status || i.status === f.status) && (!f.category || i.category === f.category) &&
      (!q || (i.title + " " + i.description + " " + i.location).toLowerCase().includes(q))
    ).sort((a, b) => b.id - a.id);
  },
  async get(id) { const item = load().find((i) => i.id === Number(id)); if (!item) throw new Error("Item not found"); return item; },
  async create(fd) {
    const item = Object.fromEntries(fd);
    const file = item.photo; delete item.photo;
    item.image_url = file && file.size ? await readFile(file) : "";
    item.id = Date.now();
    save([...load(), item]);
    return item;
  },
  async setStatus(id, status) { save(load().map((i) => (i.id === Number(id) ? { ...i, status } : i))); },
  async remove(id) { save(load().filter((i) => i.id !== Number(id))); },
};

const api = CONFIG.USE_MOCK ? mockApi : realApi;
