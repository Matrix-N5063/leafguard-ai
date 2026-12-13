const API_BASE = "https://leafguard-ai-frontend.vercel.app/";

const authModal = document.getElementById("auth-modal");
const tabLogin = document.getElementById("tab-login");
const tabRegister = document.getElementById("tab-register");
const nameGroup = document.getElementById("name-group");
const authTitle = document.getElementById("auth-title");
const authSubmitBtn = document.getElementById("auth-submit-btn");
const authForm = document.getElementById("auth-form");
const authError = document.getElementById("auth-error");
const userGreeting = document.getElementById("user-greeting");
const logoutBtn = document.getElementById("logout-btn");

const howModal = document.getElementById("how-modal");
const openHowLink = document.getElementById("open-how-link");
const closeHowBtn = document.getElementById("close-how-btn");

const historyModal = document.getElementById("history-modal");
const historyBtn = document.getElementById("history-btn");
const openHistoryLink = document.getElementById("open-history-link");
const closeHistoryBtn = document.getElementById("close-history-btn");
const historyList = document.getElementById("history-list");

const heroSection = document.getElementById("hero-section");
const chatWorkspace = document.getElementById("chat-workspace");
const navHome = document.getElementById("nav-home");
const openChatLink = document.getElementById("open-chat-link");
const backHomeBtn = document.getElementById("back-home-btn");
const clearChatBtn = document.getElementById("clear-chat-btn");
const chatFeed = document.getElementById("chat-feed");

const dropZone = document.getElementById("drop-zone");
const chatDropZone = document.getElementById("chat-drop-zone");
const fileInput = document.getElementById("file-input");
const uploadBtn = document.getElementById("upload-btn");
const browseLink = document.getElementById("browse-link");
const chatUploadBtn = document.getElementById("chat-upload-btn");
const chatSendBtn = document.getElementById("chat-send-btn");
const chatNoteInput = document.getElementById("chat-note-input");

let isRegisterMode = false;
let currentUser = JSON.parse(localStorage.getItem("leafguard_user") || "null");

function updateAuthUI() {
  if (currentUser) {
    authModal.classList.add("hidden");
    if (userGreeting) userGreeting.textContent = `Hi, ${currentUser.name}`;
  } else {
    authModal.classList.remove("hidden");
  }
}
updateAuthUI();

function showHomeView() {
  chatWorkspace.classList.add("hidden");
  heroSection.classList.remove("hidden");
  navHome.classList.add("active");
  openChatLink.classList.remove("active");
}

function showChatView() {
  heroSection.classList.add("hidden");
  chatWorkspace.classList.remove("hidden");
  navHome.classList.remove("active");
  openChatLink.classList.add("active");
}

if (navHome) navHome.addEventListener("click", (e) => { e.preventDefault(); showHomeView(); });
if (openChatLink) openChatLink.addEventListener("click", (e) => { e.preventDefault(); showChatView(); });
if (backHomeBtn) backHomeBtn.addEventListener("click", showHomeView);

if (clearChatBtn) {
  clearChatBtn.addEventListener("click", () => {
    chatFeed.innerHTML = `
      <div class="ai-welcome-msg">
        <div class="logo-orb small-orb">🌿</div>
        <p>Session cleared! Upload a leaf photo below to start a fresh AI diagnosis.</p>
      </div>`;
  });
}

if (openHowLink) {
  openHowLink.addEventListener("click", (e) => {
    e.preventDefault();
    howModal.classList.remove("hidden");
  });
}
if (closeHowBtn) closeHowBtn.addEventListener("click", () => howModal.classList.add("hidden"));
if (howModal) {
  howModal.addEventListener("click", (e) => {
    if (e.target === howModal) howModal.classList.add("hidden");
  });
}

tabLogin.addEventListener("click", () => {
  isRegisterMode = false;
  tabLogin.classList.add("active");
  tabRegister.classList.remove("active");
  nameGroup.classList.add("hidden");
  authTitle.textContent = "Sign In to LeafGuard AI";
  authSubmitBtn.textContent = "Sign In";
  authError.textContent = "";
});

tabRegister.addEventListener("click", () => {
  isRegisterMode = true;
  tabRegister.classList.add("active");
  tabLogin.classList.remove("active");
  nameGroup.classList.remove("hidden");
  authTitle.textContent = "Create Your Account";
  authSubmitBtn.textContent = "Create Account";
  authError.textContent = "";
});

authForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  authError.textContent = "";
  const endpoint = isRegisterMode ? "/register" : "/login";
  const payload = {
    name: document.getElementById("auth-name").value.trim(),
    email: document.getElementById("auth-email").value.trim(),
    password: document.getElementById("auth-password").value,
  };

  try {
    const res = await fetch(`${API_BASE}${endpoint}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await res.json();
    if (!res.ok) {
      authError.textContent = data.detail || "Authentication failed.";
      return;
    }
    currentUser = { name: data.name, email: data.email };
    localStorage.setItem("leafguard_user", JSON.stringify(currentUser));
    updateAuthUI();
  } catch (err) {
    authError.textContent = "Backend server offline. Start Uvicorn on port 8000.";
  }
});

if (logoutBtn) {
  logoutBtn.addEventListener("click", () => {
    localStorage.removeItem("leafguard_user");
    currentUser = null;
    showHomeView();
    updateAuthUI();
  });
}
async function openHistory() {
  historyModal.classList.remove("hidden");
  const labelEl = document.getElementById("history-user-label");
  if (labelEl) {
    labelEl.textContent = currentUser
      ? `Saved scans for ${currentUser.email}`
      : "Saved Cloud Scans";
  }
  historyList.innerHTML = "<p>Loading your history...</p>";

  try {
    const res = await fetch(`${API_BASE}/history`);
    const data = await res.json();
    const items = data.history || [];
    if (!items.length) {
      historyList.innerHTML = "<p>No scans recorded yet. Upload a leaf photo to begin!</p>";
      return;
    }
    historyList.innerHTML = items
      .map(
        (item) => `
        <div class="history-item">
          <div class="history-item-head">
            <strong>${item.disease}</strong>
            <span>${item.confidence}% Confidence</span>
          </div>
          <small>${item.filename} • ${item.timestamp}</small>
          <p><strong>Organic:</strong> ${item.organic}<br><strong>Chemical:</strong> ${item.chemical}</p>
        </div>`
      )
      .join("");
  } catch (err) {
    historyList.innerHTML = "<p>Could not load history. Ensure backend is running.</p>";
  }
}

if (historyBtn) historyBtn.addEventListener("click", openHistory);
if (openHistoryLink) {
  openHistoryLink.addEventListener("click", (e) => {
    e.preventDefault();
    openHistory();
  });
}
if (closeHistoryBtn) closeHistoryBtn.addEventListener("click", () => historyModal.classList.add("hidden"));
if (historyModal) {
  historyModal.addEventListener("click", (e) => {
    if (e.target === historyModal) historyModal.classList.add("hidden");
  });
}

if (uploadBtn) uploadBtn.addEventListener("click", () => fileInput.click());
if (browseLink) browseLink.addEventListener("click", () => fileInput.click());
if (chatUploadBtn) chatUploadBtn.addEventListener("click", () => fileInput.click());
if (chatSendBtn) chatSendBtn.addEventListener("click", () => fileInput.click());

function setupDropZone(zone) {
  if (!zone) return;
  zone.addEventListener("dragover", (e) => {
    e.preventDefault();
    zone.classList.add("drag-over");
  });
  zone.addEventListener("dragleave", () => zone.classList.remove("drag-over"));
  zone.addEventListener("drop", (e) => {
    e.preventDefault();
    zone.classList.remove("drag-over");
    const droppedFile = e.dataTransfer.files[0];
    if (droppedFile) handleImageUpload(droppedFile);
  });
}
setupDropZone(dropZone);
setupDropZone(chatDropZone);

fileInput.addEventListener("change", (e) => {
  const pickedFile = e.target.files[0];
  if (pickedFile) {
    handleImageUpload(pickedFile);
    fileInput.value = "";
  }
});

async function handleImageUpload(file) {
  showChatView();

  const imageUrl = URL.createObjectURL(file);
  const noteText = chatNoteInput ? chatNoteInput.value.trim() : "";
  if (chatNoteInput) chatNoteInput.value = "";

  const userMsg = document.createElement("div");
  userMsg.className = "chat-msg user-msg";
  userMsg.innerHTML = `
    <div class="msg-bubble user-bubble">
      <img src="${imageUrl}" alt="Uploaded leaf" class="chat-leaf-preview" />
      ${noteText ? `<p class="user-note">${noteText}</p>` : ""}
      <span class="file-tag">${file.filename || file.name}</span>
    </div>
  `;
  chatFeed.appendChild(userMsg);

  const loadingMsg = document.createElement("div");
  loadingMsg.className = "chat-msg ai-msg";
  loadingMsg.innerHTML = `
    <div class="msg-bubble ai-bubble">
      <p>🌿 Analyzing leaf with Gemini Vision AI...</p>
    </div>
  `;
  chatFeed.appendChild(loadingMsg);
  chatFeed.scrollTop = chatFeed.scrollHeight;

  const formData = new FormData();
  formData.append("file", file);

  try {
    const res = await fetch(`${API_BASE}/predict`, {
      method: "POST",
      body: formData,
    });
    const data = await res.json();
    if (!res.ok) {
      throw new Error(data.detail || "Prediction failed.");
    }

    const pred = (data.predictions && data.predictions[0]) || {
      disease: "Unknown Plant Condition",
      confidence: 0,
      organic: "Prune damaged leaves and apply organic neem oil.",
      chemical: "Apply a broad-spectrum copper fungicide.",
    };

    loadingMsg.innerHTML = `
      <div class="msg-bubble ai-bubble diagnosis-card">
        <div class="diag-header">
          <h3>${pred.disease}</h3>
          <span class="conf-badge">${pred.confidence}% Confidence</span>
        </div>
        <div class="care-grid">
          <div class="care-box organic-box">
            <strong>🌱 ORGANIC CARE</strong>
            <p>${pred.organic}</p>
          </div>
          <div class="care-box chemical-box">
            <strong>🧪 CHEMICAL TREATMENT</strong>
            <p>${pred.chemical}</p>
          </div>
        </div>
      </div>
    `;
  } catch (err) {
    loadingMsg.innerHTML = `
      <div class="msg-bubble ai-bubble error-bubble">
        <p>⚠️ Error: ${err.message}</p>
      </div>
    `;
  }
  chatFeed.scrollTop = chatFeed.scrollHeight;
}
