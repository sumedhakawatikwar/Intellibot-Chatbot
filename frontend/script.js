
/* --------------------------------------------------
   IntelliBot - Frontend JavaScript
   Step 19.8: Chat History Management
-------------------------------------------------- */


// --------------------------------------------------
// HTML elements
// --------------------------------------------------

const chatMessages =
    document.getElementById("chatMessages");

const messageInput =
    document.getElementById("messageInput");

const sendBtn =
    document.getElementById("sendBtn");

const pdfInput =
    document.getElementById("pdfInput");

const documentStatus =
    document.getElementById("documentStatus");

const newChatBtn =
    document.getElementById("newChatBtn");

const generalModeBtn =
    document.getElementById("generalModeBtn");

const documentModeBtn =
    document.getElementById("documentModeBtn");

const modeLabel =
    document.getElementById("modeLabel");

const notesModeBtn =
    document.getElementById("notesModeBtn");

const audioToggle =
    document.getElementById("audioToggle");

const micBtn =
    document.getElementById("micBtn");

const notesPanel =
    document.getElementById("notesPanel");

const notesList =
    document.getElementById("notesList");

const noteTitle =
    document.getElementById("noteTitle");

const noteContent =
    document.getElementById("noteContent");

const saveNoteBtn =
    document.getElementById("saveNoteBtn");

const speakNoteBtn =
    document.getElementById("speakNoteBtn");

const deleteNoteBtn =
    document.getElementById("deleteNoteBtn");

const notesStatus =
    document.getElementById("notesStatus");

const explainPdfBtn =
    document.getElementById("explainPdfBtn");

const pdfNotesBtn =
    document.getElementById("pdfNotesBtn");

const documentActions =
    document.getElementById("documentActions");

const composerArea =
    document.querySelector(".composer-area");

const savedDocumentsSelect =
    document.getElementById("savedDocumentsSelect");

const refreshDocumentsBtn =
    document.getElementById("refreshDocumentsBtn");

const documentCount =
    document.getElementById("documentCount");


// Step 19: Chat history elements

const chatHistoryList =
    document.getElementById("chatHistoryList");

const chatHistoryStatus =
    document.getElementById("chatHistoryStatus");

const refreshChatsBtn =
    document.getElementById("refreshChatsBtn");

const renameChatDialog =
    document.getElementById("renameChatDialog");

const renameChatForm =
    document.getElementById("renameChatForm");

const renameChatInput =
    document.getElementById("renameChatInput");

const cancelRenameBtn =
    document.getElementById("cancelRenameBtn");

const deleteChatDialog =
    document.getElementById("deleteChatDialog");

const cancelDeleteBtn =
    document.getElementById("cancelDeleteBtn");

const confirmDeleteBtn =
    document.getElementById("confirmDeleteBtn");


// --------------------------------------------------
// Application state
// --------------------------------------------------

const STORAGE_KEY =
    "intellibot_conversations_v1";

let currentMode = "general";

const SPEAK_KEY = "intellibot_speak_answers";

let speakAnswers =
    localStorage.getItem(SPEAK_KEY) === "1";

let userLocation = null;

let savedNotes = [];

let activeNoteId = null;

let recognition = null;
let micListening = false;
let micPrefix = "";
let micFinal = "";
let micInterim = "";
let micStream = null;
let micAudioContext = null;
let micProcessor = null;
let micMute = null;
let micSamples = [];
let micSampleRate = 48000;
let micSpeechFrames = 0;
let micSilenceFrames = 0;
let micUseLocal = false;
let micTranscribeChain = Promise.resolve();

let documentId = null;
let documentFilename = null;
let documentChunks = null;

let isBusy = false;

let savedDocuments = [];
let savedConversations = [];

let selectedActionChatId = null;
let openMenuChatId = null;

const AUTH_KEY = "intellibot_auth";

const loginScreen =
    document.getElementById("loginScreen");

const loginForm =
    document.getElementById("loginForm");

const loginUsername =
    document.getElementById("loginUsername");

const loginPassword =
    document.getElementById("loginPassword");

const loginError =
    document.getElementById("loginError");

const loginSubmit =
    document.getElementById("loginSubmit");

const loginSwitch =
    document.getElementById("loginSwitch");

const loginIntro =
    document.getElementById("loginIntro");

const roleStudent =
    document.getElementById("roleStudent");

const roleAdmin =
    document.getElementById("roleAdmin");

const toastStack =
    document.getElementById("toastStack");

const accountName =
    document.getElementById("accountName");

const logoutBtn =
    document.getElementById("logoutBtn");

const appContainer =
    document.querySelector(".app-container");

let creatingAccount = false;
let loginRole = "student";

const conversationIds = {
    general: null,
    document: null
};

const chatHistories = {
    general: [],
    document: []
};


// --------------------------------------------------
// API helper
// --------------------------------------------------

function authHeaders(extra = {}) {

    const headers = {
        ...extra
    };

    const token =
        localStorage.getItem(AUTH_KEY);

    if (token) {
        headers.Authorization = `Bearer ${token}`;
    }

    return headers;
}


function showLogin(message = "") {

    loginError.textContent = message;
    loginScreen.hidden = false;
    appContainer.hidden = true;
    loginUsername.focus();

}


function showPushNotification(title, message) {

    const toast =
        document.createElement("div");

    toast.className = "push-toast";
    toast.setAttribute("role", "status");

    const icon =
        document.createElement("div");

    icon.className = "push-icon";
    icon.textContent = "🤖";

    const content =
        document.createElement("div");

    content.className = "push-content";

    const row =
        document.createElement("div");

    row.className = "push-row";

    const appName =
        document.createElement("span");

    appName.className = "push-app";
    appName.textContent = "IntelliBot";

    const time =
        document.createElement("span");

    time.className = "push-time";
    time.textContent = "now";

    const heading =
        document.createElement("strong");

    heading.textContent = title;

    const body =
        document.createElement("p");

    body.textContent = message;

    row.appendChild(appName);
    row.appendChild(time);
    content.appendChild(row);
    content.appendChild(heading);
    content.appendChild(body);
    toast.appendChild(icon);
    toast.appendChild(content);
    toastStack.appendChild(toast);

    window.setTimeout(() => {
        toast.classList.add("push-toast-out");
    }, 4200);

    window.setTimeout(() => {
        toast.remove();
    }, 4600);

}


function roleLabel(role) {

    return role === "admin"
        ? "Admin"
        : "Student";

}


function showApp(username, role = "student") {

    accountName.textContent =
        `${username} · ${roleLabel(role)}`;
    loginScreen.hidden = true;
    appContainer.hidden = false;
    loginPassword.value = "";
    loginError.textContent = "";

}


async function apiRequest(
    url,
    options = {}
) {

    const response = await fetch(
        url,
        {
            ...options,
            headers: authHeaders(
                options.headers || {}
            )
        }
    );

    let data;

    try {
        data = await response.json();
    } catch {
        data = {};
    }

    if (response.status === 401) {

        localStorage.removeItem(AUTH_KEY);
        showLogin("Please log in again.");

        throw new Error("Please log in.");

    }

    if (!response.ok) {

        throw new Error(
            typeof data.detail === "string"
                ? data.detail
                : `Request failed (${response.status}).`
        );

    }

    return data;
}


// --------------------------------------------------
// Save application state
// --------------------------------------------------

function saveConversationState() {

    try {

        const state = {

            conversationIds: {
                general: conversationIds.general,
                document: conversationIds.document
            },

            document: {
                id: documentId,
                filename: documentFilename,
                totalChunks: documentChunks
            }

        };

        localStorage.setItem(
            STORAGE_KEY,
            JSON.stringify(state)
        );

    } catch (error) {

        console.warn(
            "Could not save IntelliBot state:",
            error
        );

    }
}


// --------------------------------------------------
// Load saved application state
// --------------------------------------------------

function loadConversationState() {

    try {

        const saved =
            localStorage.getItem(STORAGE_KEY);

        if (!saved) {
            return;
        }

        const state = JSON.parse(saved);

        const ids =
            state.conversationIds || {};

        conversationIds.general =
            typeof ids.general === "string"
                ? ids.general
                : null;

        conversationIds.document =
            typeof ids.document === "string"
                ? ids.document
                : null;

        const savedDocument =
            state.document || {};

        documentId =
            typeof savedDocument.id === "string"
                ? savedDocument.id
                : null;

        documentFilename =
            typeof savedDocument.filename === "string"
                ? savedDocument.filename
                : null;

        documentChunks =
            Number.isInteger(
                savedDocument.totalChunks
            )
                ? savedDocument.totalChunks
                : null;

    } catch (error) {

        console.warn(
            "Could not restore IntelliBot state:",
            error
        );

    }

    updateDocumentStatus();
}


// --------------------------------------------------
// Update active PDF status
// --------------------------------------------------

function updateDocumentStatus() {

    if (
        currentMode !== "document" ||
        !documentId
    ) {

        documentStatus.hidden = true;
        documentStatus.textContent = "";
        documentActions.hidden = true;

        return;
    }

    documentActions.hidden = false;

    documentStatus.hidden = false;

    const filename =
        documentFilename ||
        "Previously uploaded PDF";

    const chunkInfo =
        documentChunks !== null
            ? ` — ${documentChunks} chunks indexed`
            : "";

    documentStatus.textContent =
        `📄 ${filename}${chunkInfo} — Ready`;
}


// --------------------------------------------------
// Add a message to the UI
// --------------------------------------------------

function addMessage(
    text,
    role,
    saveToHistory = true,
    withActions = false
) {

    const welcome =
        document.querySelector(
            ".welcome-screen"
        );

    if (welcome) {
        welcome.remove();
    }

    const message =
        document.createElement("div");

    message.className =
        `message ${role}-message`;

    const body =
        document.createElement("div");

    body.className = "message-text";
    body.textContent = String(text);

    message.appendChild(body);

    if (withActions) {
        message.appendChild(
            buildMessageActions()
        );
    }

    chatMessages.appendChild(message);

    chatMessages.scrollTop =
        chatMessages.scrollHeight;

    if (
        saveToHistory &&
        (currentMode === "general" ||
            currentMode === "document")
    ) {

        chatHistories[currentMode].push({
            text: String(text),
            role
        });

    }

    return message;
}


function setMessageText(message, text) {

    const body =
        message.querySelector(".message-text");

    if (body) {
        body.textContent = String(text);
    } else {
        message.textContent = String(text);
    }

}


function attachMessageActions(message) {

    if (message.querySelector(".message-actions")) {
        return;
    }

    message.appendChild(
        buildMessageActions()
    );

}


function buildMessageActions() {

    const actions =
        document.createElement("div");

    actions.className = "message-actions";

    const listen =
        document.createElement("button");

    listen.type = "button";
    listen.textContent = "Listen";

    listen.addEventListener("click", () => {

        const body =
            actions.parentElement
                ?.querySelector(".message-text");

        speakText(body ? body.textContent : "");

    });

    const note =
        document.createElement("button");

    note.type = "button";
    note.textContent = "Save note";

    note.addEventListener("click", () => {

        const body =
            actions.parentElement
                ?.querySelector(".message-text");

        saveChatNote(
            body ? body.textContent : ""
        );

    });

    actions.appendChild(listen);
    actions.appendChild(note);

    return actions;

}


function speakText(text) {

    const spoken = String(text || "").trim();

    if (!spoken) {
        return;
    }

    if (!("speechSynthesis" in window)) {

        alert(
            "This browser cannot play spoken answers. Use Chrome or Edge."
        );

        return;
    }

    window.speechSynthesis.cancel();

    const utterance =
        new SpeechSynthesisUtterance(spoken);

    utterance.rate = 1;
    utterance.lang = "en-US";

    window.speechSynthesis.speak(utterance);

}


function updateAudioToggle() {

    audioToggle.setAttribute(
        "aria-pressed",
        speakAnswers ? "true" : "false"
    );

    audioToggle.textContent =
        speakAnswers
            ? "Audio on"
            : "Audio off";

}


function looksLikeWeather(question) {

    return /\b(weather|forecast|temperature|humid|raining|rain|snow)\b/i
        .test(question);

}


function mentionsPlace(question) {

    return /\b(in|at|for|around|near)\s+[A-Za-z]/i
        .test(question);

}


function ensureLocation(question) {

    if (
        userLocation ||
        !looksLikeWeather(question) ||
        mentionsPlace(question) ||
        !navigator.geolocation
    ) {
        return Promise.resolve();
    }

    return new Promise((resolve) => {

        navigator.geolocation.getCurrentPosition(
            (position) => {

                userLocation = {
                    latitude: position.coords.latitude,
                    longitude: position.coords.longitude
                };

                resolve();

            },
            () => resolve(),
            {
                enableHighAccuracy: false,
                timeout: 8000,
                maximumAge: 300000
            }
        );

    });

}


// --------------------------------------------------
// Render current chat
// --------------------------------------------------

function renderChatHistory() {

    chatMessages.innerHTML = "";

    const messages =
        chatHistories[currentMode];

    if (messages.length === 0) {

        let welcomeMessage;

        if (currentMode === "general") {

            welcomeMessage =
                "Welcome to IntelliBot! " +
                "How can I help you?";

        } else if (documentId) {

            welcomeMessage =
                `Your PDF "${documentFilename || "document"}" ` +
                "is ready. Ask me anything about it.";

        } else {

            welcomeMessage =
                "Upload or select a saved PDF " +
                "to start asking document questions.";

        }

        addMessage(
            welcomeMessage,
            "bot",
            false
        );

        return;
    }

    messages.forEach((item) => {

        addMessage(
            item.text,
            item.role,
            false,
            item.role === "bot"
        );

    });
}


// --------------------------------------------------
// Enable or disable inputs
// --------------------------------------------------

function setBusy(busy) {

    isBusy = busy;

    sendBtn.disabled = busy;
    pdfInput.disabled = busy;
    messageInput.disabled = busy;

    newChatBtn.disabled = busy;
    generalModeBtn.disabled = busy;
    documentModeBtn.disabled = busy;

    savedDocumentsSelect.disabled = busy;
    refreshDocumentsBtn.disabled = busy;

    refreshChatsBtn.disabled = busy;

    notesModeBtn.disabled = busy;
    audioToggle.disabled = busy;
    micBtn.disabled = busy;
    explainPdfBtn.disabled = busy;
    pdfNotesBtn.disabled = busy;
    saveNoteBtn.disabled = busy;
    deleteNoteBtn.disabled = busy;
    speakNoteBtn.disabled = busy;
}


// --------------------------------------------------
// Switch chat mode
// --------------------------------------------------

function setMode(mode) {

    if (isBusy) {
        return;
    }

    if (
        mode !== "general" &&
        mode !== "document" &&
        mode !== "notes"
    ) {
        return;
    }

    currentMode = mode;

    generalModeBtn.classList.toggle(
        "active",
        mode === "general"
    );

    documentModeBtn.classList.toggle(
        "active",
        mode === "document"
    );

    notesModeBtn.classList.toggle(
        "active",
        mode === "notes"
    );

    const labels = {
        general: "General Chat",
        document: "Document Chat",
        notes: "Notes"
    };

    modeLabel.textContent = labels[mode];

    newChatBtn.textContent =
        mode === "notes"
            ? "+ New Note"
            : "+ New Chat";

    const showingNotes = mode === "notes";

    notesPanel.hidden = !showingNotes;
    chatMessages.hidden = showingNotes;
    composerArea.hidden = showingNotes;

    messageInput.placeholder =
        mode === "general"
            ? "Message IntelliBot..."
            : "Ask a question about your PDF...";

    if (!showingNotes) {
        renderChatHistory();
    }

    updateDocumentStatus();

    renderConversationList();

    if (showingNotes) {

        loadNotes().catch((error) => {

            notesStatus.textContent =
                `Could not load notes: ${error.message}`;

        });

    }
}


// --------------------------------------------------
// Get or create conversation ID
// --------------------------------------------------

async function getConversationId(mode) {

    if (conversationIds[mode]) {
        return conversationIds[mode];
    }

    const payload = {
        chat_type: mode
    };

    if (mode === "document") {

        if (!documentId) {

            throw new Error(
                "Please select a PDF first."
            );

        }

        payload.document_id = documentId;
    }

    const data = await apiRequest(
        "/new-chat",
        {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify(payload)
        }
    );

    conversationIds[mode] =
        data.conversation_id;

    saveConversationState();

    return data.conversation_id;
}


// --------------------------------------------------
// Restore messages from SQLite
// --------------------------------------------------

async function restoreConversation(mode) {

    const conversationId =
        conversationIds[mode];

    if (!conversationId) {
        return;
    }

    const data = await apiRequest(
        `/conversation/${encodeURIComponent(
            conversationId
        )}`
    );

    const messages =
        Array.isArray(data.messages)
            ? data.messages
            : [];

    chatHistories[mode] = messages

        .filter((message) =>

            message &&

            (
                message.role === "user" ||
                message.role === "assistant"
            ) &&

            typeof message.content === "string"

        )

        .map((message) => ({

            text: message.content,

            role:
                message.role === "user"
                    ? "user"
                    : "bot"

        }));

    if (mode === "document") {

        if (data.document_id) {

            const matchingDocument =
                savedDocuments.find(
                    (doc) =>
                        doc.document_id === data.document_id
                );

            documentId =
                data.document_id;

            documentFilename =
                matchingDocument?.filename ||
                documentFilename;

            documentChunks =
                matchingDocument?.total_chunks ??
                documentChunks;

        } else if (messages.length > 0) {

            // Legacy conversations may not have
            // document associations.
            console.warn(
                "Document conversation has no PDF association."
            );

        }
    }

    if (currentMode === mode) {
        renderChatHistory();
    }
}


// --------------------------------------------------
// Load saved PDF documents
// --------------------------------------------------

async function loadSavedDocuments() {

    const data = await apiRequest(
        "/documents",
        {
            cache: "no-store"
        }
    );

    if (!Array.isArray(data.documents)) {

        throw new Error(
            "Unexpected document list format."
        );

    }

    savedDocuments = data.documents;

    renderSavedDocuments();

    return savedDocuments;
}


// --------------------------------------------------
// Render saved PDF dropdown
// --------------------------------------------------

function renderSavedDocuments() {

    savedDocumentsSelect.innerHTML = "";

    const placeholder =
        document.createElement("option");

    placeholder.value = "";

    placeholder.textContent =
        savedDocuments.length > 0
            ? "Select a saved PDF..."
            : "No saved PDFs found";

    savedDocumentsSelect.appendChild(
        placeholder
    );

    savedDocuments.forEach((doc) => {

        const option =
            document.createElement("option");

        option.value =
            doc.document_id;

        option.textContent =
            doc.filename ||
            `Document ${doc.document_id.slice(0, 8)}`;

        savedDocumentsSelect.appendChild(
            option
        );

    });

    const currentExists =
        savedDocuments.some(
            (doc) =>
                doc.document_id === documentId
        );

    savedDocumentsSelect.value =
        currentExists ? documentId : "";

    documentCount.textContent =
        savedDocuments.length === 1
            ? "1 saved PDF"
            : `${savedDocuments.length} saved PDFs`;
}


// --------------------------------------------------
// Select a saved PDF
// --------------------------------------------------

function selectSavedDocument(selectedId) {

    if (isBusy) {
        return;
    }

    const selectedDocument =
        savedDocuments.find(
            (doc) =>
                doc.document_id === selectedId
        );

    if (!selectedDocument) {

        renderSavedDocuments();
        return;
    }

    if (documentId === selectedId) {

        setMode("document");
        return;
    }

    documentId =
        selectedDocument.document_id;

    documentFilename =
        selectedDocument.filename;

    documentChunks =
        Number.isInteger(
            selectedDocument.total_chunks
        )
            ? selectedDocument.total_chunks
            : null;

    // Switching PDFs creates a fresh chat.
    conversationIds.document = null;
    chatHistories.document = [];

    saveConversationState();

    setMode("document");

    renderSavedDocuments();

    updateDocumentStatus();

    addMessage(
        `Selected PDF: ${documentFilename}\n` +
        `Indexed chunks: ${documentChunks ?? "Unknown"}\n\n` +
        "You can now ask questions about this document.",
        "bot",
        false
    );
}


// --------------------------------------------------
// Refresh saved documents
// --------------------------------------------------

async function refreshSavedDocuments() {

    if (isBusy) {
        return;
    }

    setBusy(true);

    documentCount.textContent =
        "Refreshing documents...";

    try {

        await loadSavedDocuments();

    } catch (error) {

        console.error(
            "Document refresh failed:",
            error
        );

        documentCount.textContent =
            "Could not load documents.";

    } finally {

        setBusy(false);

    }
}


// --------------------------------------------------
// STEP 19.8 - Load saved conversations
// --------------------------------------------------

async function loadSavedConversations() {

    const data = await apiRequest(
        "/conversations",
        {
            cache: "no-store"
        }
    );

    if (!Array.isArray(data.conversations)) {

        throw new Error(
            "Unexpected conversation list format."
        );

    }

    savedConversations =
        data.conversations;

    renderConversationList();

    return savedConversations;
}


// --------------------------------------------------
// STEP 19.8 - Render conversation sidebar
// --------------------------------------------------

function renderConversationList() {

    chatHistoryList.innerHTML = "";

    if (savedConversations.length === 0) {

        chatHistoryStatus.textContent =
            "No saved conversations yet.";

        return;
    }

    chatHistoryStatus.textContent = "";

    const visibleChats = savedConversations.filter(
        (chat) => (chat.message_count || 0) > 0
    );

    if (visibleChats.length === 0) {

        chatHistoryStatus.textContent =
            "No saved conversations yet.";

        return;
    }

    visibleChats.forEach((chat) => {

        const item =
            document.createElement("div");

        item.className = "history-item";

        const isActive =
            conversationIds[currentMode] ===
            chat.conversation_id;

        item.classList.toggle(
            "active",
            isActive
        );

        // Main conversation button.
        const chatButton =
            document.createElement("button");

        chatButton.type = "button";
        chatButton.className =
            "history-chat-button";

        chatButton.title =
            chat.title || "New Chat";

        const icon =
            document.createElement("span");

        icon.className =
            "history-chat-icon";

        icon.textContent =
            chat.chat_type === "document"
                ? "📄"
                : "💬";

        const textWrap =
            document.createElement("span");

        textWrap.className =
            "history-chat-text";

        const title =
            document.createElement("span");

        title.className =
            "history-chat-title";

        title.textContent =
            chat.title || "New Chat";

        const questionCount = Math.max(
            1,
            Math.round((chat.message_count || 0) / 2)
        );

        const meta =
            document.createElement("small");

        meta.className =
            "history-chat-meta";

        meta.textContent =
            questionCount === 1
                ? "1 question in this chat"
                : `${questionCount} questions in this chat`;

        textWrap.appendChild(title);
        textWrap.appendChild(meta);

        chatButton.appendChild(icon);
        chatButton.appendChild(textWrap);

        chatButton.addEventListener(
            "click",
            () => openSavedConversation(
                chat.conversation_id
            )
        );

        // Three-dot menu button.
        const menuButton =
            document.createElement("button");

        menuButton.type = "button";
        menuButton.className =
            "history-menu-button";

        menuButton.textContent = "⋯";
        menuButton.title =
            "Conversation options";

        menuButton.setAttribute(
            "aria-label",
            `Options for ${chat.title || "New Chat"}`
        );

        const menu =
            document.createElement("div");

        menu.className = "history-menu";
        menu.hidden = true;

        const renameButton =
            document.createElement("button");

        renameButton.type = "button";
        renameButton.textContent =
            "✏️ Rename";

        renameButton.addEventListener(
            "click",
            () => {

                closeAllHistoryMenus();

                showRenameDialog(
                    chat.conversation_id
                );

            }
        );

        const deleteButton =
            document.createElement("button");

        deleteButton.type = "button";
        deleteButton.className =
            "history-delete-action";

        deleteButton.textContent =
            "🗑️ Delete";

        deleteButton.addEventListener(
            "click",
            () => {

                closeAllHistoryMenus();

                showDeleteDialog(
                    chat.conversation_id
                );

            }
        );

        menu.appendChild(renameButton);
        menu.appendChild(deleteButton);

        menuButton.addEventListener(
            "click",
            (event) => {

                event.stopPropagation();

                const wasHidden =
                    menu.hidden;

                closeAllHistoryMenus();

                menu.hidden = !wasHidden;

                openMenuChatId =
                    menu.hidden
                        ? null
                        : chat.conversation_id;

            }
        );

        item.appendChild(chatButton);
        item.appendChild(menuButton);
        item.appendChild(menu);

        chatHistoryList.appendChild(item);

    });
}


// --------------------------------------------------
// Close conversation action menus
// --------------------------------------------------

function closeAllHistoryMenus() {

    document.querySelectorAll(
        ".history-menu"
    ).forEach((menu) => {

        menu.hidden = true;

    });

    openMenuChatId = null;
}


// --------------------------------------------------
// STEP 19.8 - Open saved conversation
// --------------------------------------------------

async function openSavedConversation(
    conversationId
) {

    if (isBusy) {
        return;
    }

    setBusy(true);

    chatHistoryStatus.textContent =
        "Opening conversation...";

    try {

        const data = await apiRequest(
            `/conversation/${encodeURIComponent(
                conversationId
            )}`
        );

        const mode =
            data.chat_type === "document"
                ? "document"
                : "general";

        if (
            mode === "document" &&
            !data.document_id
        ) {

            throw new Error(
                "This document conversation has no associated PDF."
            );

        }

        // Restore associated PDF.
        if (mode === "document") {

            const matchingDocument =
                savedDocuments.find(
                    (doc) =>
                        doc.document_id === data.document_id
                );

            if (!matchingDocument) {

                throw new Error(
                    "The PDF associated with this conversation is unavailable."
                );

            }

            documentId =
                matchingDocument.document_id;

            documentFilename =
                matchingDocument.filename;

            documentChunks =
                matchingDocument.total_chunks ?? null;

            renderSavedDocuments();
        }

        conversationIds[mode] =
            conversationId;

        chatHistories[mode] =
            (data.messages || [])

                .filter((message) =>

                    message &&
                    (
                        message.role === "user" ||
                        message.role === "assistant"
                    )

                )

                .map((message) => ({

                    text: message.content,

                    role:
                        message.role === "user"
                            ? "user"
                            : "bot"

                }));

        currentMode = mode;

        saveConversationState();

        // Update navigation and messages.
        setBusy(false);

        setMode(mode);

        renderConversationList();

        messageInput.value = "";

        messageInput.focus();

    } catch (error) {

        console.error(
            "Could not open saved chat:",
            error
        );

        alert(
            `Could not open conversation: ${error.message}`
        );

    } finally {

        setBusy(false);

        chatHistoryStatus.textContent = "";

    }
}


// --------------------------------------------------
// STEP 19.8 - Rename conversation
// --------------------------------------------------

function showRenameDialog(
    conversationId
) {

    if (isBusy) {
        return;
    }

    const chat =
        savedConversations.find(
            (item) =>
                item.conversation_id === conversationId
        );

    if (!chat) {
        return;
    }

    selectedActionChatId =
        conversationId;

    renameChatInput.value =
        chat.title || "";

    renameChatDialog.showModal();

    renameChatInput.focus();
    renameChatInput.select();
}


async function submitRename(event) {

    event.preventDefault();

    if (
        isBusy ||
        !selectedActionChatId
    ) {
        return;
    }

    const title =
        renameChatInput.value.trim();

    if (!title) {
        return;
    }

    const conversationId =
        selectedActionChatId;

    setBusy(true);

    try {

        await apiRequest(
            `/conversation/${encodeURIComponent(
                conversationId
            )}/rename`,
            {
                method: "PATCH",

                headers: {
                    "Content-Type": "application/json"
                },

                body: JSON.stringify({
                    title
                })
            }
        );

        renameChatDialog.close();

        selectedActionChatId = null;

        await loadSavedConversations();

    } catch (error) {

        alert(
            `Could not rename conversation: ${error.message}`
        );

    } finally {

        setBusy(false);

    }
}


// --------------------------------------------------
// STEP 19.8 - Delete conversation
// --------------------------------------------------

function showDeleteDialog(
    conversationId
) {

    if (isBusy) {
        return;
    }

    selectedActionChatId =
        conversationId;

    deleteChatDialog.showModal();
}


async function confirmDelete() {

    if (
        isBusy ||
        !selectedActionChatId
    ) {
        return;
    }

    const conversationId =
        selectedActionChatId;

    setBusy(true);

    try {

        await apiRequest(
            `/conversation/${encodeURIComponent(
                conversationId
            )}`,
            {
                method: "DELETE"
            }
        );

        // Clear local references to deleted chat.
        for (const mode of [
            "general",
            "document"
        ]) {

            if (
                conversationIds[mode] ===
                conversationId
            ) {

                conversationIds[mode] = null;
                chatHistories[mode] = [];

            }

        }

        saveConversationState();

        deleteChatDialog.close();

        selectedActionChatId = null;

        await loadSavedConversations();

        renderChatHistory();

    } catch (error) {

        alert(
            `Could not delete conversation: ${error.message}`
        );

    } finally {

        setBusy(false);

    }
}


// --------------------------------------------------
// Refresh chat history sidebar
// --------------------------------------------------

async function refreshSavedConversations() {

    if (isBusy) {
        return;
    }

    setBusy(true);

    chatHistoryStatus.textContent =
        "Refreshing conversations...";

    try {

        await loadSavedConversations();

    } catch (error) {

        console.error(
            "Chat history refresh failed:",
            error
        );

        chatHistoryStatus.textContent =
            "Could not load conversations.";

    } finally {

        setBusy(false);

    }
}


// --------------------------------------------------
// Restore application after page refresh
// --------------------------------------------------

async function restoreSavedChats() {

    loadConversationState();

    setBusy(true);

    try {

        // Load saved PDFs.
        try {

            await loadSavedDocuments();

        } catch (error) {

            console.warn(
                "Could not load saved PDFs:",
                error
            );

            documentCount.textContent =
                "Could not load saved PDFs.";

        }

        // Load conversation sidebar.
        try {

            await loadSavedConversations();

        } catch (error) {

            console.warn(
                "Could not load conversations:",
                error
            );

            chatHistoryStatus.textContent =
                "Could not load saved conversations.";

        }

        // Restore previously active chats.
        for (const mode of [
            "general",
            "document"
        ]) {

            if (!conversationIds[mode]) {
                continue;
            }

            try {

                await restoreConversation(mode);

            } catch (error) {

                console.warn(
                    `Could not restore ${mode} chat:`,
                    error
                );

                conversationIds[mode] = null;
                chatHistories[mode] = [];

            }

        }

        saveConversationState();

    } finally {

        setBusy(false);

        renderChatHistory();
        renderConversationList();

        updateDocumentStatus();

    }
}


// --------------------------------------------------
// Send a message
// --------------------------------------------------

async function sendMessage() {

    if (isBusy) {
        return;
    }

    const question =
        messageInput.value.trim();

    if (!question) {
        return;
    }

    if (micListening) {
        await finishDictation();
    }

    if (
        currentMode === "document" &&
        !documentId
    ) {

        addMessage(
            "Please upload or select a saved PDF first.",
            "bot",
            false
        );

        return;
    }

    const mode = currentMode;

    addMessage(
        question,
        "user"
    );

    messageInput.value = "";

    setBusy(true);

    const loadingMessage = addMessage(
        "IntelliBot is thinking...",
        "bot",
        false
    );

    try {

        if (mode === "general") {
            await ensureLocation(question);
        }

        const conversationId =
            await getConversationId(mode);

        const endpoint =
            mode === "general"
                ? "/chat"
                : "/ask-document";

        const payload =
            mode === "general"
                ? {
                    question,
                    conversation_id: conversationId,
                    latitude: userLocation?.latitude ?? null,
                    longitude: userLocation?.longitude ?? null
                }
                : {
                    document_id: documentId,
                    question,
                    conversation_id: conversationId
                };

        const data = await apiRequest(
            endpoint,
            {
                method: "POST",

                headers: {
                    "Content-Type": "application/json"
                },

                body: JSON.stringify(payload)
            }
        );

        const answer =
            data.answer ||
            "No answer was returned.";

        setMessageText(
            loadingMessage,
            answer
        );

        attachMessageActions(loadingMessage);

        chatHistories[mode].push({
            text: answer,
            role: "bot"
        });

        if (speakAnswers) {
            speakText(answer);
        }

        // Refresh recent chats after each answer.
        try {

            await loadSavedConversations();

        } catch (error) {

            console.warn(
                "Could not refresh recent chats:",
                error
            );

        }

    } catch (error) {

        const errorMessage =
            `Error: ${error.message}`;

        setMessageText(
            loadingMessage,
            errorMessage
        );

        attachMessageActions(loadingMessage);

        chatHistories[mode].push({
            text: errorMessage,
            role: "bot"
        });

    } finally {

        setBusy(false);

        messageInput.focus();

    }
}


// --------------------------------------------------
// Upload PDF
// --------------------------------------------------

async function uploadPDF() {

    const file =
        pdfInput.files[0];

    if (!file || isBusy) {
        return;
    }

    if (
        !file.name.toLowerCase().endsWith(".pdf")
    ) {

        addMessage(
            "Please select a PDF file.",
            "bot",
            false
        );

        pdfInput.value = "";
        return;
    }

    if (
        file.size > 10 * 1024 * 1024
    ) {

        addMessage(
            "PDF must be smaller than 10 MB.",
            "bot",
            false
        );

        pdfInput.value = "";
        return;
    }

    const formData =
        new FormData();

    formData.append(
        "file",
        file
    );

    setBusy(true);

    documentStatus.hidden = false;

    documentStatus.textContent =
        "Uploading and indexing PDF...";

    try {

        const response = await fetch(
            "/upload-pdf",
            {
                method: "POST",
                headers: authHeaders(),
                body: formData
            }
        );

        const data = await response.json();

        if (!response.ok) {

            throw new Error(
                typeof data.detail === "string"
                    ? data.detail
                    : "PDF upload failed."
            );

        }

        if (!data.document_id) {

            throw new Error(
                "Server did not return a document ID."
            );

        }

        documentId =
            data.document_id;

        documentFilename =
            data.filename || file.name;

        documentChunks =
            Number.isInteger(data.total_chunks)
                ? data.total_chunks
                : null;

        // New PDF starts with fresh chat history.
        conversationIds.document = null;
        chatHistories.document = [];

        saveConversationState();

        try {

            await loadSavedDocuments();

        } catch (error) {

            console.warn(
                "Could not refresh PDF list:",
                error
            );

        }

        setBusy(false);

        setMode("document");

        updateDocumentStatus();

        addMessage(
            `PDF uploaded successfully: ${documentFilename}\n` +
            `Pages: ${data.page_count}\n` +
            `Indexed chunks: ${documentChunks}\n\n` +
            "I will explain it out loud, and you can save study notes.",
            "bot",
            false,
            true
        );

        await explainCurrentPdf(true);

    } catch (error) {

        documentStatus.textContent =
            `Upload failed: ${error.message}`;

    } finally {

        pdfInput.value = "";

        setBusy(false);

    }
}


// --------------------------------------------------
// Explain the selected PDF out loud
// --------------------------------------------------

async function explainCurrentPdf(autoSpeak = false) {

    if (!documentId || isBusy) {
        return;
    }

    if (currentMode !== "document") {
        setMode("document");
    }

    setBusy(true);

    const loadingMessage = addMessage(
        "Preparing a spoken explanation of your PDF...",
        "bot",
        false
    );

    try {

        const conversationId =
            await getConversationId("document");

        const data = await apiRequest(
            `/documents/${encodeURIComponent(documentId)}/explain`,
            {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({
                    conversation_id: conversationId
                })
            }
        );

        const prompt =
            `Explain this PDF out loud: ${
                data.filename || documentFilename || "document"
            }`;

        loadingMessage.remove();

        addMessage(prompt, "user");

        addMessage(
            data.explanation || "I could not explain this PDF.",
            "bot",
            true,
            true
        );

        if (autoSpeak || speakAnswers) {
            speakText(data.explanation || "");
        }

        try {
            await loadSavedConversations();
        } catch (error) {
            console.warn(error);
        }

    } catch (error) {

        setMessageText(
            loadingMessage,
            `Could not explain the PDF: ${error.message}`
        );

        attachMessageActions(loadingMessage);

    } finally {

        setBusy(false);
        messageInput.focus();

    }

}


// --------------------------------------------------
// Turn the selected PDF into study notes
// --------------------------------------------------

async function makeStudyNotes() {

    if (!documentId || isBusy) {
        return;
    }

    setBusy(true);

    const loadingMessage = addMessage(
        "Writing study notes from your PDF...",
        "bot",
        false
    );

    try {

        const conversationId =
            await getConversationId("document");

        const data = await apiRequest(
            `/documents/${encodeURIComponent(documentId)}/study-notes`,
            {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({
                    conversation_id: conversationId
                })
            }
        );

        const note = data.note || {};

        loadingMessage.remove();

        addMessage(
            `Make study notes from ${data.filename || documentFilename}`,
            "user"
        );

        addMessage(
            note.content || "I could not create notes from this PDF.",
            "bot",
            true,
            true
        );

        activeNoteId = note.id ?? null;

        if (speakAnswers && note.content) {
            speakText(note.content);
        }

        try {
            await loadSavedConversations();
        } catch (error) {
            console.warn(error);
        }

        setBusy(false);

        setMode("notes");

        notesStatus.textContent =
            "Study notes saved. You can edit them here.";

    } catch (error) {

        setMessageText(
            loadingMessage,
            `Could not create study notes: ${error.message}`
        );

        attachMessageActions(loadingMessage);

        setBusy(false);

    }

}


// --------------------------------------------------
// Notes workspace
// --------------------------------------------------

async function loadNotes() {

    const data = await apiRequest("/notes");

    savedNotes = Array.isArray(data.notes)
        ? data.notes
        : [];

    const stillThere = savedNotes.some(
        (note) => note.id === activeNoteId
    );

    if (!stillThere) {
        activeNoteId = savedNotes[0]?.id ?? null;
    }

    renderNotes();
    showActiveNote();
}


function renderNotes() {

    notesList.innerHTML = "";

    if (savedNotes.length === 0) {

        const empty =
            document.createElement("p");

        empty.className = "notes-status";
        empty.textContent =
            "No notes yet. Save a chat answer, or make study notes from a PDF.";

        notesList.appendChild(empty);
        return;
    }

    savedNotes.forEach((note) => {

        const button =
            document.createElement("button");

        button.type = "button";
        button.className = "note-item";

        button.classList.toggle(
            "active",
            note.id === activeNoteId
        );

        const title =
            document.createElement("strong");

        title.textContent = note.title;

        const meta =
            document.createElement("small");

        meta.textContent =
            note.source === "pdf"
                ? "From a PDF"
                : note.source === "chat"
                    ? "From chat"
                    : "Written here";

        button.appendChild(title);
        button.appendChild(meta);

        button.addEventListener("click", () => {

            activeNoteId = note.id;
            renderNotes();
            showActiveNote();

        });

        notesList.appendChild(button);

    });

}


function showActiveNote() {

    const note = savedNotes.find(
        (item) => item.id === activeNoteId
    );

    if (!note) {

        if (savedNotes.length === 0) {
            noteTitle.value = "";
            noteContent.value = "";
        }

        return;
    }

    noteTitle.value = note.title || "";
    noteContent.value = note.content || "";
}


async function saveCurrentNote() {

    if (isBusy) {
        return;
    }

    const title = noteTitle.value.trim();
    const content = noteContent.value.trim();

    if (!title || !content) {

        notesStatus.textContent =
            "Add a title and some note text first.";

        return;
    }

    setBusy(true);

    try {

        if (activeNoteId) {

            await apiRequest(
                `/notes/${activeNoteId}`,
                {
                    method: "PATCH",
                    headers: {
                        "Content-Type": "application/json"
                    },
                    body: JSON.stringify({
                        title,
                        content
                    })
                }
            );

        } else {

            const note = await apiRequest(
                "/notes",
                {
                    method: "POST",
                    headers: {
                        "Content-Type": "application/json"
                    },
                    body: JSON.stringify({
                        title,
                        content,
                        source: "manual"
                    })
                }
            );

            activeNoteId = note.id;
        }

        await loadNotes();

        notesStatus.textContent = "Note saved.";

    } catch (error) {

        notesStatus.textContent =
            `Could not save note: ${error.message}`;

    } finally {

        setBusy(false);

    }

}


async function deleteCurrentNote() {

    if (isBusy || !activeNoteId) {
        return;
    }

    setBusy(true);

    try {

        await apiRequest(
            `/notes/${activeNoteId}`,
            {
                method: "DELETE"
            }
        );

        activeNoteId = null;

        await loadNotes();

        notesStatus.textContent = "Note deleted.";

    } catch (error) {

        notesStatus.textContent =
            `Could not delete note: ${error.message}`;

    } finally {

        setBusy(false);

    }

}


async function saveChatNote(text) {

    const content = String(text || "").trim();

    if (!content || isBusy) {
        return;
    }

    const firstLine =
        content.split("\n")[0].trim() || "Chat note";

    const title =
        firstLine.length > 80
            ? `${firstLine.slice(0, 77)}...`
            : firstLine;

    try {

        await apiRequest(
            "/notes",
            {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({
                    title,
                    content,
                    source: "chat",
                    document_id:
                        currentMode === "document"
                            ? documentId
                            : null
                })
            }
        );

        addMessage(
            "Saved to Notes. Open Notes in the sidebar to edit it.",
            "bot",
            false
        );

    } catch (error) {

        addMessage(
            `Could not save note: ${error.message}`,
            "bot",
            false
        );

    }

}


function writeDictation() {

    const spoken = [micFinal, micInterim]
        .map((part) => part.trim())
        .filter(Boolean)
        .join(" ");

    messageInput.value = [micPrefix, spoken]
        .filter(Boolean)
        .join(" ");

    messageInput.dispatchEvent(
        new Event("input")
    );

}


function appendHeardText(text) {

    const clean = String(text || "").trim();

    if (!clean) {
        return;
    }

    micFinal = [micFinal, clean]
        .filter(Boolean)
        .join(" ");

    micInterim = "";
    writeDictation();

}


function averageLevel(samples) {

    if (!samples.length) {
        return 0;
    }

    let total = 0;

    for (let index = 0; index < samples.length; index += 1) {
        total += samples[index] * samples[index];
    }

    return Math.sqrt(total / samples.length);

}


function downsampleAudio(
    samples,
    inputRate,
    outputRate
) {

    if (inputRate === outputRate) {
        return samples;
    }

    const ratio = inputRate / outputRate;
    const length = Math.floor(samples.length / ratio);
    const result = new Float32Array(length);

    for (let index = 0; index < length; index += 1) {
        result[index] = samples[Math.floor(index * ratio)];
    }

    return result;

}


function encodeWav(samples, sampleRate) {

    const buffer = new ArrayBuffer(44 + samples.length * 2);
    const view = new DataView(buffer);

    function writeText(offset, text) {

        for (let index = 0; index < text.length; index += 1) {
            view.setUint8(offset + index, text.charCodeAt(index));
        }

    }

    writeText(0, "RIFF");
    view.setUint32(4, 36 + samples.length * 2, true);
    writeText(8, "WAVE");
    writeText(12, "fmt ");
    view.setUint32(16, 16, true);
    view.setUint16(20, 1, true);
    view.setUint16(22, 1, true);
    view.setUint32(24, sampleRate, true);
    view.setUint32(28, sampleRate * 2, true);
    view.setUint16(32, 2, true);
    view.setUint16(34, 16, true);
    writeText(36, "data");
    view.setUint32(40, samples.length * 2, true);

    let offset = 44;

    for (let index = 0; index < samples.length; index += 1) {

        const clamped = Math.max(
            -1,
            Math.min(1, samples[index])
        );

        view.setInt16(
            offset,
            clamped < 0 ? clamped * 0x8000 : clamped * 0x7fff,
            true
        );

        offset += 2;

    }

    return new Blob(
        [buffer],
        { type: "audio/wav" }
    );

}


function queueTranscription(samples) {

    const audio = downsampleAudio(
        samples,
        micSampleRate,
        16000
    );

    if (audio.length < 1600) {
        return micTranscribeChain;
    }

    const wav = encodeWav(audio, 16000);

    micTranscribeChain = micTranscribeChain
        .then(async () => {

            const formData = new FormData();

            formData.append(
                "file",
                wav,
                "speech.wav"
            );

            const response = await fetch(
                "/transcribe",
                {
                    method: "POST",
                    headers: authHeaders(),
                    body: formData
                }
            );

            const data = await response.json();

            if (!response.ok) {

                throw new Error(
                    typeof data.detail === "string"
                        ? data.detail
                        : "Could not transcribe speech."
                );

            }

            appendHeardText(data.text);

        })
        .catch((error) => {

            console.warn(
                "Transcription failed:",
                error
            );

        });

    return micTranscribeChain;

}


function takeSpeechSamples() {

    if (!micSamples.length) {
        return null;
    }

    const total = micSamples.reduce(
        (count, chunk) => count + chunk.length,
        0
    );

    const merged = new Float32Array(total);
    let offset = 0;

    micSamples.forEach((chunk) => {
        merged.set(chunk, offset);
        offset += chunk.length;
    });

    micSamples = [];
    micSpeechFrames = 0;
    micSilenceFrames = 0;

    return merged;

}


function onMicrophoneAudio(event) {

    if (!micListening || !micUseLocal) {
        return;
    }

    const channel = event.inputBuffer.getChannelData(0);
    const copy = new Float32Array(channel.length);

    copy.set(channel);
    micSamples.push(copy);

    const level = averageLevel(copy);
    const frameSeconds = copy.length / micSampleRate;

    if (level > 0.015) {
        micSpeechFrames += 1;
        micSilenceFrames = 0;
    } else if (micSpeechFrames > 0) {
        micSilenceFrames += frameSeconds;
    }

    const spokenSeconds =
        micSamples.reduce(
            (count, chunk) => count + chunk.length,
            0
        ) / micSampleRate;

    const phraseReady =
        micSpeechFrames >= 3 &&
        micSilenceFrames > 0.7;

    const tooLong = spokenSeconds > 8;

    if (phraseReady || tooLong) {

        const samples = takeSpeechSamples();

        if (samples) {
            queueTranscription(samples);
        }

    }

}


async function startLocalCapture() {

    micStream = await navigator.mediaDevices.getUserMedia({
        audio: {
            echoCancellation: true,
            noiseSuppression: true
        }
    });

    micAudioContext = new AudioContext();
    micSampleRate = micAudioContext.sampleRate;

    const source =
        micAudioContext.createMediaStreamSource(
            micStream
        );

    micProcessor =
        micAudioContext.createScriptProcessor(
            4096,
            1,
            1
        );

    micMute = micAudioContext.createGain();
    micMute.gain.value = 0;

    micProcessor.onaudioprocess = onMicrophoneAudio;

    source.connect(micProcessor);
    micProcessor.connect(micMute);
    micMute.connect(micAudioContext.destination);

    if (micAudioContext.state === "suspended") {
        await micAudioContext.resume();
    }

}


function releaseMicrophone() {

    if (recognition) {

        try {
            recognition.onend = null;
            recognition.onerror = null;
            recognition.stop();
        } catch {
            recognition = null;
        }

    }

    recognition = null;

    if (micProcessor) {
        micProcessor.onaudioprocess = null;
        micProcessor.disconnect();
        micProcessor = null;
    }

    if (micMute) {
        micMute.disconnect();
        micMute = null;
    }

    if (micStream) {

        micStream.getTracks().forEach((track) => {
            track.stop();
        });

        micStream = null;
    }

    if (micAudioContext) {
        micAudioContext.close();
        micAudioContext = null;
    }

}


async function finishDictation() {

    micListening = false;
    setMicListening(false);

    const samples = takeSpeechSamples();

    releaseMicrophone();

    if (samples && micUseLocal && micSpeechFrames >= 0) {

        const level = averageLevel(samples);

        if (level > 0.01) {
            await queueTranscription(samples);
        }

    }

    await micTranscribeChain;

    micPrefix = messageInput.value.trim();
    micFinal = "";
    micInterim = "";
    messageInput.focus();

}


function setMicListening(active) {

    micBtn.classList.toggle(
        "listening",
        active
    );

    micBtn.title = active
        ? "Stop listening"
        : "Speak your question";

    micBtn.setAttribute(
        "aria-pressed",
        active ? "true" : "false"
    );

    if (currentMode !== "notes") {

        messageInput.placeholder = active
            ? "Listening... speak now"
            : (
                currentMode === "general"
                    ? "Message IntelliBot..."
                    : "Ask a question about your PDF..."
            );

    }

}


async function toggleMicrophone() {

    if (micListening) {
        await finishDictation();
        return;
    }

    if (!navigator.mediaDevices?.getUserMedia) {

        alert(
            "This browser cannot use the microphone."
        );

        return;
    }

    micPrefix = messageInput.value.trim();
    micFinal = "";
    micInterim = "";
    micSamples = [];
    micSpeechFrames = 0;
    micSilenceFrames = 0;
    micUseLocal = false;
    micListening = true;
    setMicListening(true);

    try {
        await startLocalCapture();
        micUseLocal = true;
    } catch {

        micListening = false;
        releaseMicrophone();
        setMicListening(false);

        alert(
            "Allow microphone access for this page, " +
            "then click the mic again."
        );

    }

}


// --------------------------------------------------
// Start a new chat
// --------------------------------------------------

function newChat() {

    if (isBusy) {
        return;
    }

    if (currentMode === "notes") {

        activeNoteId = null;
        noteTitle.value = "";
        noteContent.value = "";
        notesStatus.textContent = "New note.";
        renderNotes();
        noteTitle.focus();
        return;
    }

    conversationIds[currentMode] = null;

    chatHistories[currentMode] = [];

    saveConversationState();

    renderChatHistory();
    renderConversationList();

    messageInput.value = "";
    messageInput.focus();
}


// --------------------------------------------------
// Event listeners
// --------------------------------------------------

sendBtn.addEventListener(
    "click",
    sendMessage
);

messageInput.addEventListener(
    "keydown",
    (event) => {

        if (
            event.key === "Enter" &&
            !event.shiftKey
        ) {

            event.preventDefault();

            sendMessage();

        }

    }
);

pdfInput.addEventListener(
    "change",
    uploadPDF
);

generalModeBtn.addEventListener(
    "click",
    () => setMode("general")
);

documentModeBtn.addEventListener(
    "click",
    () => setMode("document")
);

newChatBtn.addEventListener(
    "click",
    newChat
);

notesModeBtn.addEventListener(
    "click",
    () => setMode("notes")
);

audioToggle.addEventListener(
    "click",
    () => {

        speakAnswers = !speakAnswers;

        localStorage.setItem(
            SPEAK_KEY,
            speakAnswers ? "1" : "0"
        );

        updateAudioToggle();

        if (!speakAnswers && "speechSynthesis" in window) {
            window.speechSynthesis.cancel();
        }

    }
);

micBtn.addEventListener(
    "click",
    toggleMicrophone
);

explainPdfBtn.addEventListener(
    "click",
    () => explainCurrentPdf(true)
);

pdfNotesBtn.addEventListener(
    "click",
    makeStudyNotes
);

saveNoteBtn.addEventListener(
    "click",
    saveCurrentNote
);

deleteNoteBtn.addEventListener(
    "click",
    deleteCurrentNote
);

speakNoteBtn.addEventListener(
    "click",
    () => speakText(
        `${noteTitle.value}. ${noteContent.value}`
    )
);

savedDocumentsSelect.addEventListener(
    "change",
    (event) => {

        if (event.target.value) {

            selectSavedDocument(
                event.target.value
            );

        }

    }
);

refreshDocumentsBtn.addEventListener(
    "click",
    refreshSavedDocuments
);

refreshChatsBtn.addEventListener(
    "click",
    refreshSavedConversations
);


// Rename dialog events

renameChatForm.addEventListener(
    "submit",
    submitRename
);

cancelRenameBtn.addEventListener(
    "click",
    () => renameChatDialog.close()
);


// Delete dialog events

confirmDeleteBtn.addEventListener(
    "click",
    confirmDelete
);

cancelDeleteBtn.addEventListener(
    "click",
    () => deleteChatDialog.close()
);


// Close menus when clicking elsewhere.

document.addEventListener(
    "click",
    (event) => {

        if (
            !event.target.closest(
                ".history-menu"
            ) &&
            !event.target.closest(
                ".history-menu-button"
            )
        ) {

            closeAllHistoryMenus();

        }

    }
);


// Close menus with Escape.

document.addEventListener(
    "keydown",
    (event) => {

        if (event.key === "Escape") {

            closeAllHistoryMenus();

        }

    }
);


// --------------------------------------------------
// Initialize IntelliBot
// --------------------------------------------------

function setLoginRole(role) {

    loginRole = role === "admin"
        ? "admin"
        : "student";

    roleStudent.classList.toggle(
        "active",
        loginRole === "student"
    );

    roleAdmin.classList.toggle(
        "active",
        loginRole === "admin"
    );

    setLoginMode(creatingAccount);

}


function setLoginMode(registering) {

    creatingAccount = registering;

    const label = roleLabel(loginRole);

    loginSubmit.textContent = registering
        ? `Create ${label.toLowerCase()} account`
        : `Sign in as ${label.toLowerCase()}`;

    loginSwitch.textContent = registering
        ? "I already have an account"
        : "Create an account";

    const article = loginRole === "admin"
        ? "an"
        : "a";

    loginIntro.textContent = registering
        ? `Create ${article} ${label.toLowerCase()} account with your email.`
        : `Sign in as ${article} ${label.toLowerCase()}.`;

    loginPassword.autocomplete = registering
        ? "new-password"
        : "current-password";

    loginError.textContent = "";

}


roleStudent.addEventListener(
    "click",
    () => setLoginRole("student")
);

roleAdmin.addEventListener(
    "click",
    () => setLoginRole("admin")
);

loginSwitch.addEventListener(
    "click",
    () => setLoginMode(!creatingAccount)
);

loginForm.addEventListener(
    "submit",
    async (event) => {

        event.preventDefault();

        loginError.textContent = "";
        loginSubmit.disabled = true;

        try {

            const response = await fetch(
                creatingAccount
                    ? "/auth/register"
                    : "/auth/login",
                {
                    method: "POST",
                    headers: {
                        "Content-Type": "application/json"
                    },
                    body: JSON.stringify({
                        username: loginUsername.value.trim(),
                        password: loginPassword.value,
                        role: loginRole
                    })
                }
            );

            const data = await response.json();

            if (!response.ok) {

                throw new Error(
                    typeof data.detail === "string"
                        ? data.detail
                        : "Could not sign in."
                );

            }

            if (creatingAccount) {

                const username =
                    loginUsername.value.trim();

                setLoginMode(false);
                loginUsername.value = username;
                loginPassword.value = "";
                loginIntro.textContent =
                    "Account created. Sign in to continue.";
                loginPassword.focus();

                showPushNotification(
                    `${roleLabel(loginRole)} account created`,
                    data.email_sent
                        ? "Check your email, then sign in."
                        : "Sign in with this email to continue."
                );

                return;

            }

            localStorage.setItem(
                AUTH_KEY,
                data.token
            );

            showApp(data.username, data.role);
            setMode("general");
            await restoreSavedChats();

            showPushNotification(
                "Logged in successfully",
                data.email_sent
                    ? `Signed in as ${roleLabel(data.role)}. A confirmation email was sent.`
                    : `Signed in as ${roleLabel(data.role)}.`
            );

        } catch (error) {

            loginError.textContent = error.message;

        } finally {

            loginSubmit.disabled = false;

        }

    }
);

logoutBtn.addEventListener(
    "click",
    async () => {

        try {

            await apiRequest(
                "/auth/logout",
                { method: "POST" }
            );

        } catch {
            // The session is cleared locally either way.
        }

        localStorage.removeItem(AUTH_KEY);
        showLogin();

    }
);

updateAudioToggle();

setLoginRole("student");
setMode("general");

async function startApp() {

    const token = localStorage.getItem(AUTH_KEY);

    if (!token) {
        showLogin();
        return;
    }

    try {

        const me = await apiRequest("/auth/me");

        showApp(me.username, me.role);
        await restoreSavedChats();

    } catch {

        localStorage.removeItem(AUTH_KEY);
        showLogin();

    }

}

startApp();
