const inputText = document.getElementById("inputText");
const translateBtn = document.getElementById("translateBtn");
const translateBtnLabel = document.getElementById("translateBtnLabel");
const spinner = document.getElementById("spinner");
const outputText = document.getElementById("outputText");
const errorMessage = document.getElementById("errorMessage");
const copyBtn = document.getElementById("copyBtn");
const swapBtn = document.getElementById("swapBtn");
const charCount = document.getElementById("charCount");

const sourceLanguage = document.getElementById("sourceLanguage");
const targetLanguage = document.getElementById("targetLanguage");

const MAX_LENGTH = inputText.maxLength > 0 ? inputText.maxLength : 5000;

let currentTranslation = "";
let copyResetTimer = null;

function setLoading(isLoading) {
    translateBtn.disabled = isLoading;
    spinner.classList.toggle("hidden", !isLoading);
    translateBtnLabel.textContent = isLoading ? "Translating..." : "Translate";
}

function resetCopyButton() {
    clearTimeout(copyResetTimer);
    copyResetTimer = null;
    copyBtn.textContent = "Copy";
}

function showResult(text) {
    currentTranslation = text;
    outputText.textContent = text;
    outputText.classList.add("success");
    errorMessage.textContent = "";
    errorMessage.classList.add("hidden");
    copyBtn.classList.remove("hidden");
    resetCopyButton();
}

function showError(message, keepResult = false) {
    errorMessage.textContent = "Error: " + message;
    errorMessage.classList.remove("hidden");

    if (!keepResult) {
        currentTranslation = "";
        outputText.textContent = "";
        outputText.classList.remove("success");
        copyBtn.classList.add("hidden");
        resetCopyButton();
    }
}

function updateCharCount() {
    const length = inputText.value.length;
    charCount.textContent = length + " / " + MAX_LENGTH;
    charCount.classList.toggle("limit", length >= MAX_LENGTH);
}

async function readJsonResponse(response) {
    const rawText = await response.text();

    if (!rawText) {
        return {};
    }

    try {
        return JSON.parse(rawText);
    } catch (error) {
        return {
            error: "The server returned an unexpected response. "
                + "Check the Flask console for details."
        };
    }
}

async function copyToClipboard(text) {
    // Modern browsers on HTTPS or localhost.
    if (navigator.clipboard && window.isSecureContext) {
        await navigator.clipboard.writeText(text);
        return;
    }

    // Fallback for older browsers or non-secure contexts.
    const helper = document.createElement("textarea");
    helper.value = text;
    helper.setAttribute("readonly", "");
    helper.style.position = "fixed";
    helper.style.left = "-9999px";
    document.body.appendChild(helper);
    helper.select();

    const copied = document.execCommand("copy");
    document.body.removeChild(helper);

    if (!copied) {
        throw new Error("Copy command failed");
    }
}

async function handleTranslate() {
    const text = inputText.value.trim();
    const from = sourceLanguage.value;
    const to = targetLanguage.value;

    if (text === "") {
        showError("Please enter some text to translate.");
        inputText.focus();
        return;
    }

    setLoading(true);
    errorMessage.textContent = "";
    errorMessage.classList.add("hidden");
    copyBtn.classList.add("hidden");
    outputText.classList.remove("success");
    outputText.textContent = "";

    try {
        const response = await fetch("/translate", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                text: text,
                source: from,
                target: to
            })
        });

        const data = await readJsonResponse(response);

        if (!response.ok) {
            const serverMessage = typeof data.error === "string" ? data.error : "";
            throw new Error(
                serverMessage || "Translation failed (HTTP " + response.status + ")."
            );
        }

        if (typeof data.translated_text !== "string" || data.translated_text.trim() === "") {
            throw new Error("The server returned an empty translation. Please try again.");
        }

        showResult(data.translated_text);
    } catch (error) {
        if (error instanceof TypeError) {
            // fetch() throws TypeError when the server cannot be reached.
            showError(
                "Could not connect to the server. Make sure the Flask app "
                + "is running and try again."
            );
        } else {
            showError(error.message || "Something went wrong. Please try again.");
        }
    } finally {
        setLoading(false);
    }
}

translateBtn.addEventListener("click", handleTranslate);

inputText.addEventListener("input", updateCharCount);

inputText.addEventListener("keydown", function (event) {
    if ((event.ctrlKey || event.metaKey) && event.key === "Enter") {
        event.preventDefault();
        translateBtn.click();
    }
});

swapBtn.addEventListener("click", function () {
    const oldSource = sourceLanguage.value;
    sourceLanguage.value = targetLanguage.value;
    targetLanguage.value = oldSource;

    // The old result belongs to the old direction, so remove it.
    currentTranslation = "";
    outputText.textContent = "";
    outputText.classList.remove("success");
    copyBtn.classList.add("hidden");
    errorMessage.textContent = "";
    errorMessage.classList.add("hidden");
    resetCopyButton();
    inputText.focus();
});

copyBtn.addEventListener("click", async function () {
    if (currentTranslation === "") {
        return;
    }

    try {
        await copyToClipboard(currentTranslation);
        copyBtn.textContent = "Copied!";
        clearTimeout(copyResetTimer);
        copyResetTimer = setTimeout(resetCopyButton, 1600);
    } catch (error) {
        showError(
            "Could not copy automatically. Please select the translation "
            + "and copy it manually.",
            true
        );
    }
});

updateCharCount();
