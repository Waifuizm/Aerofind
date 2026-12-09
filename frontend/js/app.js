const $ = (s) => document.querySelector(s);
const page = document.body.dataset.page;
const params = new URLSearchParams(location.search);
const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const loggedIn = () => !!sessionStorage.getItem("token");
const badge = (s) => `<span class="badge text-bg-${{ lost: "danger", found: "success", returned: "secondary" }[s] || "dark"}">${esc(s)}</span>`;

function notify(message, type = "danger") {
  $("#alert").innerHTML = `<div class="alert alert-${type}">${esc(message)}</div>`;
  window.scrollTo(0, 0);
}

function renderNav() {
  if (!$("#navbar")) return;
  $("#navbar").outerHTML = `<nav class="navbar navbar-expand-md" data-bs-theme="dark"><div class="container">
    <a class="navbar-brand fw-bold" href="index.html">✈ AeroFind</a>
    <button class="navbar-toggler" data-bs-toggle="collapse" data-bs-target="#menu" aria-label="Menu"><span class="navbar-toggler-icon"></span></button>
    <div class="collapse navbar-collapse" id="menu"><div class="navbar-nav ms-auto">
      <a class="nav-link" href="dashboard.html">Dashboard</a>
      <a class="nav-link" href="items.html">Items</a>
      <a class="nav-link" href="report.html?type=lost">Report Lost</a>
      <a class="nav-link" href="report.html?type=found">Report Found</a>
      <a class="nav-link" href="login.html" id="auth">${loggedIn() ? "Log out" : "Log in"}</a>
    </div></div></div></nav>`;
  $("#auth").addEventListener("click", () => sessionStorage.removeItem("token"));
}

function renderItems(items) {
  $("#itemList").innerHTML = items.length ? items.map((i) => `
    <div class="col-sm-6 col-lg-4"><div class="card h-100">
      ${i.image_url ? `<img class="card-img-top item-img" src="${esc(i.image_url)}" alt="${esc(i.item_name)}">` : `<div class="item-img card-img-top d-flex align-items-center justify-content-center">No photo</div>`}
      <div class="card-body">${badge(i.status)}<h5 class="mt-2">${esc(i.item_name)}</h5>
      <p class="mb-2 text-muted">${esc(i.location)} · ${esc(i.date)}</p>
      <a class="btn btn-sm btn-outline-primary" href="detail.html?id=${encodeURIComponent(i.id)}">Details</a></div>
    </div></div>`).join("") : `<p class="text-muted">No items found.</p>`;
}

async function fillCategories(first) {
    const categories = CONFIG.USE_MOCK
        ? CATEGORIES.map(c => ({id: c, name: c}))
        : await api.categories();

    $("#category").innerHTML =
        `<option value="">${esc(first)}</option>` +
        categories.map(c =>
            `<option value="${esc(c.id)}">${esc(c.name)}</option>`
        ).join("");
}

const pages = {
  login() {
    $("#loginForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      try {
        const { token } = await api.login(Object.fromEntries(new FormData(e.target)));
        sessionStorage.setItem("token", token);
        location.href = "dashboard.html";
      } catch (err) { notify(err.message); }
    });
  },
  async dashboard() {
    if (!loggedIn()) return location.replace("login.html");
    const s = await api.stats();
    $("#stats").innerHTML = [["Total", s.total], ["Lost", s.Lost], ["Found", s.Found], ["Returned", s.Returned]]
      .map(([label, n]) => `<div class="col-6 col-md-3"><div class="card card-body text-center"><div class="display-6">${esc(n)}</div>${label}</div></div>`).join("");
    renderItems((await api.list()).slice(0, 6));
  },
  async report() {
    const type = params.get("type") === "found" ? "found" : "lost";
    $("#formTitle").textContent = type === "found" ? "Report Found Item" : "Report Lost Item";
    await fillCategories("Select...");
    const photo = $("#photo"), preview = $("#preview");
    photo.addEventListener("change", () => {
      const f = photo.files[0];
      if (f && (!["image/jpeg", "image/png"].includes(f.type) || f.size > 5 * 1024 * 1024)) {
        photo.value = ""; notify("Please choose a JPG or PNG smaller than 5 MB.");
      }
      const ok = photo.files[0];
      preview.classList.toggle("d-none", !ok);
      if (ok) preview.src = URL.createObjectURL(ok);
    });
    $("#reportForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const button = e.target.querySelector("button");
      button.disabled = true;
      try {
        const data = new FormData(e.target);
        data.append("status", type);
        await api.create(data);
        e.target.reset(); preview.classList.add("d-none");
        notify("Report submitted.", "success");
      } catch (err) { notify(err.message); }
      button.disabled = false;
    });
  },
  async items() {
    await fillCategories("All categories");
    const form = $("#filters");
    let latest = 0;
    const refresh = async () => {
      const run = ++latest;
      try {
        const items = await api.list(Object.fromEntries(new FormData(form)));
        if (run === latest) renderItems(items);
      } catch (err) { notify(err.message); }
    };
    form.addEventListener("input", refresh);
    form.addEventListener("submit", (e) => e.preventDefault());
    await refresh();
  },
  async detail() {
    const i = await api.get(params.get("id"));
    $("#detail").innerHTML = `<div class="card card-body mx-auto wide">
      ${i.image_url ? `<img class="img-fluid rounded mb-3" src="${esc(i.image_url)}" alt="${esc(i.item_name)}">` : ""}
      <div>${badge(i.status)}</div><h1 class="h3 mt-2">${esc(i.item_name)}</h1><p>${esc(i.description)}</p>
      <ul><li>Category: ${esc(i.category)}</li><li>Location: ${esc(i.location)}</li><li>Date: ${esc(i.date)}</li>${i.contact ? `<li>Contact: ${esc(i.contact)}</li>` : ""}</ul>
      ${loggedIn() ? `<div><button class="btn btn-success me-2" id="returned">Mark as returned</button><button class="btn btn-outline-danger" id="delete">Delete</button></div>` : ""}</div>`;
    $("#returned")?.addEventListener("click", async () => {
      try { await api.setStatus(i.id, "returned"); location.reload(); } catch (err) { notify(err.message); }
    });
    $("#delete")?.addEventListener("click", async () => {
      if (!confirm("Delete this item?")) return;
      try { await api.remove(i.id); location.href = "items.html"; } catch (err) { notify(err.message); }
    });
  },
};

renderNav();
Promise.resolve(pages[page]?.()).catch((err) => notify(err.message));
