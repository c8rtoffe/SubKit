"use strict";

(() => {
    const SVG_NS = "http://www.w3.org/2000/svg";
    const SUCCESS_DISMISS_MS = 5000;
    const CUSTOM_MODEL_OPTION = "__custom__";
    let defaultModelId = "deepseek/deepseek-v4.1-flash";

    const navBalancePill = document.getElementById("nav-balance-pill");
    const navBalanceText = document.getElementById("nav-balance-text");
    const selectedFileName = document.getElementById("selected-file-name");
    const selectedFilePathEl = document.getElementById("selected-file-path");
    const resetBtn = document.getElementById("reset-btn");
    const browseBtn = document.getElementById("browse-btn");
    const browseBtnLabel = document.getElementById("browse-btn-label");
    const feedbackBanner = document.getElementById("feedback-banner");
    const feedbackIcon = document.getElementById("feedback-icon");
    const feedbackText = document.getElementById("feedback-text");
    const emptyState = document.getElementById("empty-state");
    const skeletonSection = document.getElementById("skeleton-section");
    const tracksSection = document.getElementById("tracks-section");
    const tracksHeading = document.getElementById("tracks-heading");
    const fileBadge = document.getElementById("file-badge");
    const tracksList = document.getElementById("tracks-list");
    const modeSegmented = document.getElementById("mode-segmented");
    const extractBtn = document.getElementById("extract-btn");

    const modeOriginalBtn = document.getElementById("mode-original-btn");
    const modeTranslateBtn = document.getElementById("mode-translate-btn");
    const panelOriginal = document.getElementById("panel-original");
    const panelTranslate = document.getElementById("panel-translate");
    const apiKeyStatusRow = document.getElementById("api-key-status-row");
    const apiKeyStatusText = document.getElementById("api-key-status-text");
    const apiKeyManageBtns = document.getElementById("api-key-manage-btns");
    const changeKeyBtn = document.getElementById("change-key-btn");
    const removeKeyBtn = document.getElementById("remove-key-btn");
    const cancelKeyBtn = document.getElementById("cancel-key-btn");
    const apiKeyEntryRow = document.getElementById("api-key-entry-row");
    const apiKeyInput = document.getElementById("api-key-input");
    const saveKeyBtn = document.getElementById("save-key-btn");
    const apiKeyStorageNote = document.getElementById("api-key-storage-note");
    const targetLanguageSelect = document.getElementById("target-language-select");
    const modelSelect = document.getElementById("model-select");
    const customModelRow = document.getElementById("custom-model-row");
    const customModelInput = document.getElementById("custom-model-input");
    const translateLangLabel = document.getElementById("translate-lang-label");
    const translateModelLabel = document.getElementById("translate-model-label");
    const translateBtn = document.getElementById("translate-btn");
    const usageSummary = document.getElementById("usage-summary");
    const usageModelEl = document.getElementById("usage-model");
    const usagePromptEl = document.getElementById("usage-prompt");
    const usageCompletionEl = document.getElementById("usage-completion");
    const usageTotalEl = document.getElementById("usage-total");
    const usageCostEl = document.getElementById("usage-cost");

    const reducedMotionQuery = window.matchMedia("(prefers-reduced-motion: reduce)");

    let isBusy = false;
    let selectedFilePath = "";
    let selectedFileType = "";
    let srtCueCount = 0;
    let selectedTrackNumber = null;
    let currentTracks = [];
    let autoDismissTimer = null;
    let lenisInstance = null;
    let apiKeyConfigured = false;
    let apiKeySource = "none";
    let isEditingKey = false;

    function prefersReducedMotion() {
        return reducedMotionQuery.matches;
    }

    function initLucideIcons() {
        if (typeof window.lucide !== "undefined" && typeof window.lucide.createIcons === "function") {
            window.lucide.createIcons();
        }
    }

    function initSmoothScrollAndMotion() {
        if (prefersReducedMotion()) {
            return;
        }

        const hasGsap = typeof window.gsap !== "undefined";
        const hasScrollTrigger = typeof window.ScrollTrigger !== "undefined";

        if (hasGsap && hasScrollTrigger) {
            window.gsap.registerPlugin(window.ScrollTrigger);
        }

        if (typeof window.Lenis !== "undefined") {
            lenisInstance = new window.Lenis({
                duration: 1.05,
                smoothWheel: true,
            });

            if (hasGsap) {
                if (hasScrollTrigger) {
                    lenisInstance.on("scroll", window.ScrollTrigger.update);
                }
                window.gsap.ticker.add((time) => {
                    lenisInstance.raf(time * 1000);
                });
                window.gsap.ticker.lagSmoothing(0);
            } else {
                const rafLoop = (time) => {
                    lenisInstance.raf(time);
                    window.requestAnimationFrame(rafLoop);
                };
                window.requestAnimationFrame(rafLoop);
            }
        }

        if (hasGsap) {
            window.gsap.from(".bento-card", {
                y: 16,
                opacity: 0,
                duration: 0.55,
                stagger: 0.08,
                ease: "power3.out",
                clearProps: "transform,opacity",
            });

            if (hasScrollTrigger) {
                window.gsap.utils.toArray(".bento-scroll").forEach((el) => {
                    window.gsap.from(el, {
                        y: 18,
                        scale: 0.985,
                        opacity: 0,
                        duration: 0.5,
                        ease: "power2.out",
                        clearProps: "transform,opacity",
                        scrollTrigger: {
                            trigger: el,
                            start: "top 92%",
                            once: true,
                        },
                    });
                });
            }
        }
    }

    function animateReveal(element, options = {}) {
        const { y = 12, staggerSelector = null } = options;
        if (prefersReducedMotion() || typeof window.gsap === "undefined") {
            return;
        }

        window.gsap.killTweensOf(element);
        window.gsap.fromTo(
            element,
            { y, opacity: 0 },
            {
                y: 0,
                opacity: 1,
                duration: 0.42,
                ease: "power3.out",
                clearProps: "transform,opacity",
            }
        );

        if (staggerSelector) {
            const children = element.querySelectorAll(staggerSelector);
            if (children.length > 0) {
                window.gsap.fromTo(
                    children,
                    { y: 8, opacity: 0 },
                    {
                        y: 0,
                        opacity: 1,
                        duration: 0.32,
                        stagger: 0.04,
                        ease: "power2.out",
                        clearProps: "transform,opacity",
                    }
                );
            }
        }
    }

    function createFallbackSvg(paths) {
        const svg = document.createElementNS(SVG_NS, "svg");
        svg.setAttribute("viewBox", "0 0 24 24");
        svg.setAttribute("class", "icon icon--sm");
        svg.setAttribute("aria-hidden", "true");

        paths.forEach((item) => {
            const el = document.createElementNS(SVG_NS, item.tag);
            Object.entries(item.attrs).forEach(([key, val]) => {
                el.setAttribute(key, String(val));
            });
            svg.appendChild(el);
        });
        return svg;
    }

    function createLucideOrFallback(kebabName, fallbackPaths) {
        if (typeof window.lucide !== "undefined" && typeof window.lucide.createIcons === "function") {
            const iconTag = document.createElement("i");
            iconTag.setAttribute("data-lucide", kebabName);
            iconTag.setAttribute("class", "icon icon--sm");
            iconTag.setAttribute("aria-hidden", "true");
            return iconTag;
        }
        return createFallbackSvg(fallbackPaths);
    }

    function createCheckmarkIcon() {
        return createLucideOrFallback("check", [
            { tag: "path", attrs: { d: "M5 12.5l4.5 4.5L19 7.5" } },
        ]);
    }

    function createFeedbackIcon(level, showSpinner) {
        if (showSpinner) {
            const spinner = document.createElement("span");
            spinner.className = "ios-spinner";
            return spinner;
        }
        if (level === "success") {
            return createLucideOrFallback("check-circle-2", [
                { tag: "circle", attrs: { cx: 12, cy: 12, r: 9 } },
                { tag: "path", attrs: { d: "M8.5 12.5l2.5 2.5 4.5-5" } },
            ]);
        }
        if (level === "warning" || level === "error") {
            return createLucideOrFallback("alert-circle", [
                { tag: "circle", attrs: { cx: 12, cy: 12, r: 9 } },
                { tag: "path", attrs: { d: "M12 8v5" } },
                { tag: "circle", attrs: { cx: 12, cy: 16, r: 0.6 } },
            ]);
        }
        return createLucideOrFallback("info", [
            { tag: "circle", attrs: { cx: 12, cy: 12, r: 9 } },
            { tag: "path", attrs: { d: "M12 11v5M12 8h.01" } },
        ]);
    }

    function attachPointerPress(element, isDisabledFn) {
        const release = () => element.classList.remove("is-pressed");

        element.addEventListener("pointerdown", (event) => {
            if (event.button !== 0 || isDisabledFn()) {
                return;
            }
            element.classList.add("is-pressed");
        });
        element.addEventListener("pointerup", release);
        element.addEventListener("pointercancel", release);
        element.addEventListener("pointerleave", release);
    }

    function triggerSubtleHaptic(ms = 8) {
        if (typeof navigator.vibrate === "function" && !prefersReducedMotion()) {
            navigator.vibrate(ms);
        }
    }

    function cancelAutoDismiss() {
        if (autoDismissTimer !== null) {
            window.clearTimeout(autoDismissTimer);
            autoDismissTimer = null;
        }
    }

    function showFeedback(message, level, options = {}) {
        const { showSpinner = false, autoDismiss = false } = options;
        cancelAutoDismiss();

        const wasHidden = feedbackBanner.hidden;
        feedbackBanner.className = `feedback feedback--${level} rounded-xl px-4 py-3 text-sm`;
        feedbackIcon.replaceChildren(createFeedbackIcon(level, showSpinner));
        feedbackText.textContent = message;
        feedbackBanner.hidden = false;
        initLucideIcons();

        if (wasHidden) {
            animateReveal(feedbackBanner, { y: -6 });
        }

        if (autoDismiss) {
            autoDismissTimer = window.setTimeout(() => {
                clearFeedback();
            }, SUCCESS_DISMISS_MS);
        }
    }

    function clearFeedback() {
        cancelAutoDismiss();
        feedbackBanner.hidden = true;
        feedbackIcon.replaceChildren();
        feedbackText.textContent = "";
    }

    function extractDisplayName(fullPath) {
        if (!fullPath) {
            return "No file selected";
        }
        const parts = fullPath.split(/[\\/]/);
        return parts[parts.length - 1] || fullPath;
    }

    function updateSelectedFileUI(filePath) {
        selectedFilePath = filePath || "";
        if (selectedFilePath) {
            const name = extractDisplayName(selectedFilePath);
            selectedFileName.textContent = name;
            selectedFileName.title = name;
            selectedFilePathEl.textContent = selectedFilePath;
            selectedFilePathEl.title = selectedFilePath;
            resetBtn.hidden = false;
            browseBtnLabel.textContent = "Change File...";
        } else {
            selectedFileName.textContent = "No file selected";
            selectedFileName.removeAttribute("title");
            selectedFilePathEl.textContent = "Click Choose MKV or SRT File to pick from your file explorer";
            selectedFilePathEl.removeAttribute("title");
            resetBtn.hidden = true;
            browseBtnLabel.textContent = "Choose MKV or SRT File...";
        }
    }

    function hasSupportedSelectedTrack() {
        if (selectedTrackNumber === null || !selectedFilePath) {
            return false;
        }
        return currentTracks.some(
            (track) => track.supported && track.track_number === selectedTrackNumber
        );
    }

    function hasReadySubtitleSource() {
        if (!selectedFilePath) {
            return false;
        }
        if (selectedFileType === "srt") {
            return srtCueCount > 0;
        }
        return hasSupportedSelectedTrack();
    }

    function getSelectedLanguage() {
        return (targetLanguageSelect && targetLanguageSelect.value) || "si";
    }

    function getSelectedModelId() {
        if (!modelSelect) {
            return defaultModelId;
        }
        if (modelSelect.value === CUSTOM_MODEL_OPTION) {
            return (customModelInput ? customModelInput.value.trim() : "") || defaultModelId;
        }
        return modelSelect.value || defaultModelId;
    }

    function updateTranslationSummaryLabels() {
        if (translateLangLabel && targetLanguageSelect) {
            const opt = targetLanguageSelect.options[targetLanguageSelect.selectedIndex];
            const name = opt ? opt.textContent.split(" (")[0] : "Sinhala";
            translateLangLabel.textContent = `${name} (.${getSelectedLanguage()}.srt)`;
        }
        if (translateModelLabel && modelSelect) {
            if (modelSelect.value === CUSTOM_MODEL_OPTION) {
                const customVal = customModelInput ? customModelInput.value.trim() : "";
                translateModelLabel.textContent = customVal || "Custom Model";
            } else {
                const opt = modelSelect.options[modelSelect.selectedIndex];
                translateModelLabel.textContent = opt ? opt.textContent : getSelectedModelId();
            }
        }
    }

    function updateActionButtonsState() {
        const mkvTrackReady = selectedFileType === "mkv" && hasSupportedSelectedTrack();
        const modelValid =
            !modelSelect ||
            modelSelect.value !== CUSTOM_MODEL_OPTION ||
            Boolean(customModelInput && customModelInput.value.trim());
        extractBtn.disabled = isBusy || !mkvTrackReady;
        translateBtn.disabled = isBusy || !apiKeyConfigured || !hasReadySubtitleSource() || !modelValid;
    }

    function setBusy(busy) {
        isBusy = busy;
        resetBtn.disabled = busy;
        browseBtn.disabled = busy;
        modeOriginalBtn.disabled = busy;
        modeTranslateBtn.disabled = busy;
        apiKeyInput.disabled = busy;
        saveKeyBtn.disabled = busy;
        changeKeyBtn.disabled = busy;
        removeKeyBtn.disabled = busy;
        cancelKeyBtn.disabled = busy;
        if (targetLanguageSelect) targetLanguageSelect.disabled = busy;
        if (modelSelect) modelSelect.disabled = busy;
        if (customModelInput) customModelInput.disabled = busy;
        updateActionButtonsState();

        const rows = tracksList.querySelectorAll(".track-row");
        rows.forEach((row) => {
            const supported = row.dataset.supported === "true";
            if (busy || !supported) {
                row.setAttribute("aria-disabled", "true");
            } else {
                row.removeAttribute("aria-disabled");
            }
        });
    }

    function setMode(mode) {
        const isTranslate = mode === "translate";

        modeOriginalBtn.classList.toggle("segment-btn--active", !isTranslate);
        modeOriginalBtn.setAttribute("aria-selected", String(!isTranslate));
        modeTranslateBtn.classList.toggle("segment-btn--active", isTranslate);
        modeTranslateBtn.setAttribute("aria-selected", String(isTranslate));

        panelOriginal.hidden = isTranslate;
        panelTranslate.hidden = !isTranslate;
    }

    function showEmptyState() {
        skeletonSection.hidden = true;
        tracksSection.hidden = true;
        emptyState.hidden = false;
    }

    function showSkeletonState() {
        emptyState.hidden = true;
        tracksSection.hidden = true;
        skeletonSection.hidden = false;
        animateReveal(skeletonSection, { y: 8 });
    }

    function resetTracksView() {
        selectedFileType = "";
        srtCueCount = 0;
        selectedTrackNumber = null;
        currentTracks = [];
        tracksList.replaceChildren();
        tracksList.hidden = false;
        modeSegmented.hidden = false;
        tracksHeading.textContent = "2. Subtitle Tracks";
        fileBadge.textContent = "";
        fileBadge.removeAttribute("title");
        usageSummary.hidden = true;
        updateActionButtonsState();
        showEmptyState();
    }

    function updateSelectedRowUI() {
        const rows = tracksList.querySelectorAll(".track-row");
        let hasFocusable = false;

        rows.forEach((row) => {
            const num = Number(row.dataset.trackNumber);
            const supported = row.dataset.supported === "true";
            const isSelected = supported && num === selectedTrackNumber;

            row.classList.toggle("track-row--selected", isSelected);
            row.setAttribute("aria-checked", isSelected ? "true" : "false");

            if (isSelected) {
                row.tabIndex = 0;
                hasFocusable = true;
            } else {
                row.tabIndex = -1;
            }
        });

        if (!hasFocusable && rows.length > 0) {
            rows[0].tabIndex = 0;
        }

        updateActionButtonsState();
    }

    function selectTrack(trackNumber) {
        if (isBusy) {
            return;
        }
        const match = currentTracks.find(
            (track) => track.supported && track.track_number === trackNumber
        );
        if (!match || selectedTrackNumber === trackNumber) {
            return;
        }
        selectedTrackNumber = trackNumber;
        updateSelectedRowUI();
        triggerSubtleHaptic(6);
    }

    function moveKeyboardSelection(currentRow, direction) {
        const rows = Array.from(tracksList.querySelectorAll(".track-row"));
        const supportedRows = rows.filter((row) => row.dataset.supported === "true");
        if (supportedRows.length === 0) {
            return;
        }
        const currentIndex = supportedRows.indexOf(currentRow);
        const nextIndex =
            currentIndex === -1
                ? 0
                : (currentIndex + direction + supportedRows.length) % supportedRows.length;
        const targetRow = supportedRows[nextIndex];
        selectTrack(Number(targetRow.dataset.trackNumber));
        targetRow.focus();
    }

    function formatShortCodec(track) {
        const raw = (track.codec_id || "").trim();
        if (raw.startsWith("S_TEXT/")) {
            return raw.replace("S_TEXT/", "");
        }
        if (raw.startsWith("S_HDMV/")) {
            return raw.replace("S_HDMV/", "");
        }
        if (raw.startsWith("S_")) {
            return raw.slice(2);
        }
        return raw || "UNKNOWN";
    }

    function renderDirectSrtReady(fileName, cueCount) {
        selectedFileType = "srt";
        srtCueCount = Number(cueCount) || 0;
        tracksList.replaceChildren();
        tracksList.hidden = true;
        modeSegmented.hidden = true;
        tracksHeading.textContent = "2. Translate SRT";

        const badgeText = `${fileName || "subtitles.srt"} · ${srtCueCount} cues`;
        fileBadge.textContent = badgeText;
        fileBadge.title = badgeText;

        skeletonSection.hidden = true;
        emptyState.hidden = true;
        tracksSection.hidden = false;
        setMode("translate");
        initLucideIcons();
        updateActionButtonsState();
        animateReveal(tracksSection, { y: 14 });

        if (typeof window.ScrollTrigger !== "undefined") {
            window.ScrollTrigger.refresh();
        }
    }

    function renderTracks(fileName, tracks) {
        selectedFileType = "mkv";
        srtCueCount = 0;
        tracksList.hidden = false;
        modeSegmented.hidden = false;
        setMode("original");
        tracksHeading.textContent = "2. Subtitle Tracks";
        tracksList.replaceChildren();
        currentTracks = Array.isArray(tracks) ? tracks : [];
        const displayFileName = fileName || "MKV file";
        fileBadge.textContent = displayFileName;
        fileBadge.title = displayFileName;

        const firstSupported = currentTracks.find((track) => track.supported);
        selectedTrackNumber = firstSupported ? firstSupported.track_number : null;

        currentTracks.forEach((track) => {
            const row = document.createElement("div");
            row.className = "track-row";
            row.setAttribute("role", "radio");
            row.setAttribute("aria-checked", "false");
            row.dataset.trackNumber = String(track.track_number);
            row.dataset.supported = track.supported ? "true" : "false";

            if (!track.supported) {
                row.classList.add("track-row--disabled");
                row.setAttribute("aria-disabled", "true");
            } else {
                attachPointerPress(row, () => isBusy || !track.supported);
            }

            const main = document.createElement("div");
            main.className = "track-row__main";

            const title = document.createElement("div");
            title.className = "track-row__title";
            title.textContent = `Track ${track.track_number} · ${track.language_display}`;

            const meta = document.createElement("div");
            meta.className = "track-row__meta";
            meta.textContent = `${track.name_display} — ${track.codec_label}`;

            main.appendChild(title);
            main.appendChild(meta);

            if (!track.supported && track.unsupported_reason) {
                const reason = document.createElement("div");
                reason.className = "track-row__reason";
                reason.textContent = track.unsupported_reason;
                main.appendChild(reason);
            }

            const trailing = document.createElement("div");
            trailing.className = "track-row__trailing";

            const badge = document.createElement("span");
            badge.className = "codec-badge";
            if (!track.supported) {
                badge.classList.add("codec-badge--unsupported");
            }
            badge.textContent = formatShortCodec(track);

            const check = document.createElement("span");
            check.className = "track-row__check";
            check.setAttribute("aria-hidden", "true");
            check.appendChild(createCheckmarkIcon());

            trailing.appendChild(badge);
            trailing.appendChild(check);

            row.appendChild(main);
            row.appendChild(trailing);

            row.addEventListener("click", () => {
                if (track.supported) {
                    selectTrack(track.track_number);
                }
            });

            row.addEventListener("keydown", (event) => {
                if (event.key === "ArrowDown" || event.key === "ArrowRight") {
                    event.preventDefault();
                    moveKeyboardSelection(row, 1);
                } else if (event.key === "ArrowUp" || event.key === "ArrowLeft") {
                    event.preventDefault();
                    moveKeyboardSelection(row, -1);
                } else if (event.key === " " || event.key === "Enter") {
                    event.preventDefault();
                    if (track.supported) {
                        selectTrack(track.track_number);
                    }
                }
            });

            tracksList.appendChild(row);
        });

        skeletonSection.hidden = true;
        emptyState.hidden = true;
        tracksSection.hidden = false;
        initLucideIcons();
        updateSelectedRowUI();
        animateReveal(tracksSection, { y: 14, staggerSelector: ".track-row" });

        if (typeof window.ScrollTrigger !== "undefined") {
            window.ScrollTrigger.refresh();
        }
    }

    function parseDownloadFilename(contentDisposition) {
        if (!contentDisposition) {
            return "subtitles.srt";
        }
        const utf8Match = contentDisposition.match(/filename\*\s*=\s*UTF-8''([^;]+)/i);
        if (utf8Match && utf8Match[1]) {
            try {
                return decodeURIComponent(utf8Match[1].trim());
            } catch (_err) {
                // Fall back to ASCII filename parameter if decoding fails.
            }
        }
        const asciiMatch = contentDisposition.match(/filename\s*=\s*"([^"]+)"/i);
        if (asciiMatch && asciiMatch[1]) {
            return asciiMatch[1].trim();
        }
        return "subtitles.srt";
    }

    function triggerBlobDownload(blob, filename) {
        const blobUrl = URL.createObjectURL(blob);
        const anchor = document.createElement("a");
        anchor.href = blobUrl;
        anchor.download = filename;
        document.body.appendChild(anchor);
        anchor.click();
        anchor.remove();
        URL.revokeObjectURL(blobUrl);
    }

    async function readErrorMessage(response, fallbackMessage) {
        try {
            const payload = await response.json();
            if (payload && typeof payload.error === "string" && payload.error.trim()) {
                return payload.error;
            }
        } catch (_err) {
            // Non-JSON response; use fallback message.
        }
        return fallbackMessage;
    }

    function renderApiKeyState() {
        if (apiKeyConfigured && !isEditingKey) {
            apiKeyStatusRow.hidden = false;
            apiKeyEntryRow.hidden = true;
            cancelKeyBtn.hidden = true;
            if (apiKeySource === "env") {
                apiKeyStatusText.textContent = "Using OPENROUTER_API_KEY env var";
                apiKeyManageBtns.hidden = true;
            } else {
                apiKeyStatusText.textContent = "API key saved";
                apiKeyManageBtns.hidden = false;
            }
            animateReveal(apiKeyStatusRow, { y: 4 });
        } else {
            apiKeyStatusRow.hidden = !apiKeyConfigured;
            apiKeyEntryRow.hidden = false;
            apiKeyManageBtns.hidden = true;
            cancelKeyBtn.hidden = !(apiKeyConfigured && apiKeySource !== "env");
            removeKeyBtn.hidden = !(apiKeyConfigured && apiKeySource === "saved");
        }
        updateActionButtonsState();
    }

    async function refreshOpenRouterBalance() {
        if (!apiKeyConfigured) {
            navBalancePill.hidden = true;
            return;
        }
        try {
            const response = await fetch("/api/translate/credits");
            if (!response.ok) {
                navBalancePill.hidden = true;
                return;
            }
            const data = await response.json();
            if (data && data.available && typeof data.remaining_usd === "number") {
                navBalanceText.textContent = `$${data.remaining_usd.toFixed(4)}`;
                navBalancePill.hidden = false;
                initLucideIcons();
            } else {
                navBalancePill.hidden = true;
            }
        } catch (_err) {
            navBalancePill.hidden = true;
        }
    }

    async function loadTranslateConfig() {
        try {
            const response = await fetch("/api/translate/config");
            if (!response.ok) {
                return;
            }
            const data = await response.json();
            apiKeyConfigured = Boolean(data.api_key_configured);
            apiKeySource = data.api_key_source || "none";
            isEditingKey = !apiKeyConfigured;
            if (typeof data.default_model === "string" && data.default_model.trim()) {
                defaultModelId = data.default_model.trim();
            }
            if (apiKeyStorageNote && data.storage_mode === "local_file") {
                apiKeyStorageNote.textContent =
                    "Stored locally with user-only (0600) permissions. Never stored in code or returned to the browser.";
            }
            if (targetLanguageSelect && Array.isArray(data.languages) && data.languages.length > 0) {
                targetLanguageSelect.replaceChildren();
                data.languages.forEach((lang) => {
                    const opt = document.createElement("option");
                    opt.value = lang.code;
                    opt.textContent = `${lang.name} (${lang.code})`;
                    targetLanguageSelect.appendChild(opt);
                });
            }
            if (modelSelect) {
                const models = Array.isArray(data.models) ? [...data.models] : [];
                if (!models.some((m) => m.id === defaultModelId)) {
                    models.unshift({ id: defaultModelId, label: defaultModelId });
                }
                modelSelect.replaceChildren();
                models.forEach((m) => {
                    const opt = document.createElement("option");
                    opt.value = m.id;
                    opt.textContent = m.label || m.id;
                    modelSelect.appendChild(opt);
                });
                const customOpt = document.createElement("option");
                customOpt.value = CUSTOM_MODEL_OPTION;
                customOpt.textContent = "Custom OpenRouter model ID...";
                modelSelect.appendChild(customOpt);
                modelSelect.value = defaultModelId;
            }
            updateTranslationSummaryLabels();
            renderApiKeyState();
            refreshOpenRouterBalance();
        } catch (_err) {
            // Keep graceful defaults if config fetch fails.
        }
    }

    async function performSrtInspect(rawPath) {
        resetTracksView();
        showSkeletonState();
        setBusy(true);
        showFeedback("Reading .srt subtitle file...", "info", { showSpinner: true });

        try {
            const response = await fetch("/api/scan-srt", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ file_path: rawPath }),
            });

            if (!response.ok) {
                const msg = await readErrorMessage(
                    response,
                    "Failed to read the .srt file."
                );
                showEmptyState();
                showFeedback(msg, "error");
                return;
            }

            const data = await response.json();
            renderDirectSrtReady(data.file_name, data.cue_count);
            triggerSubtleHaptic(10);
            const selectedOpt =
                targetLanguageSelect && targetLanguageSelect.options[targetLanguageSelect.selectedIndex];
            const langName = selectedOpt ? selectedOpt.textContent.split(" (")[0] : "Sinhala";
            showFeedback(
                `Loaded "${data.file_name}" (${data.cue_count} cues). Ready to translate to ${langName}.`,
                "success",
                { autoDismiss: true }
            );
        } catch (_err) {
            showEmptyState();
            showFeedback(
                "Could not reach the local server. Make sure the app window is still running.",
                "error"
            );
        } finally {
            setBusy(false);
        }
    }

    async function performScan(rawPath) {
        resetTracksView();
        showSkeletonState();
        setBusy(true);
        showFeedback("Scanning subtitle tracks...", "info", { showSpinner: true });

        try {
            const response = await fetch("/api/scan", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ file_path: rawPath }),
            });

            if (!response.ok) {
                const msg = await readErrorMessage(
                    response,
                    "Failed to scan the MKV file."
                );
                showEmptyState();
                showFeedback(msg, "error");
                return;
            }

            const data = await response.json();
            renderTracks(data.file_name, data.tracks);

            if (data.supported_count === 0) {
                showFeedback(
                    `Found ${data.total_count} subtitle track(s), but none use a supported text format.`,
                    "warning"
                );
            } else {
                triggerSubtleHaptic(10);
                showFeedback(
                    `Found ${data.total_count} track(s) (${data.supported_count} supported). Choose Download Original or Translate.`,
                    "success",
                    { autoDismiss: true }
                );
            }
        } catch (_err) {
            showEmptyState();
            showFeedback(
                "Could not reach the local server. Make sure the app window is still running.",
                "error"
            );
        } finally {
            setBusy(false);
        }
    }

    function formatCostDisplay(rawCost) {
        if (!rawCost || rawCost === "unknown") {
            return "N/A";
        }
        const numeric = Number(rawCost);
        if (!Number.isFinite(numeric)) {
            return rawCost;
        }
        if (numeric === 0) {
            return "$0.00 (Free)";
        }
        return `$${numeric.toFixed(6)}`;
    }

    function showUsageSummary(headers) {
        const modelUsed = headers.get("X-Translation-Model") || getSelectedModelId();
        const promptTokens = Number(headers.get("X-Tokens-Prompt") || 0);
        const completionTokens = Number(headers.get("X-Tokens-Completion") || 0);
        const totalTokens = Number(headers.get("X-Tokens-Total") || 0);
        const costText = formatCostDisplay(headers.get("X-Translation-Cost-USD"));

        usageModelEl.textContent = modelUsed;
        usagePromptEl.textContent = promptTokens.toLocaleString();
        usageCompletionEl.textContent = completionTokens.toLocaleString();
        usageTotalEl.textContent = totalTokens.toLocaleString();
        usageCostEl.textContent = costText;
        usageSummary.hidden = false;
        animateReveal(usageSummary, { y: 8 });
    }

    attachPointerPress(resetBtn, () => resetBtn.disabled);
    attachPointerPress(browseBtn, () => browseBtn.disabled);
    attachPointerPress(extractBtn, () => extractBtn.disabled);
    attachPointerPress(translateBtn, () => translateBtn.disabled);
    attachPointerPress(saveKeyBtn, () => saveKeyBtn.disabled);
    attachPointerPress(changeKeyBtn, () => changeKeyBtn.disabled);
    attachPointerPress(removeKeyBtn, () => removeKeyBtn.disabled);
    attachPointerPress(cancelKeyBtn, () => cancelKeyBtn.disabled);

    if (targetLanguageSelect) {
        targetLanguageSelect.addEventListener("change", () => {
            updateTranslationSummaryLabels();
        });
    }

    if (modelSelect) {
        modelSelect.addEventListener("change", () => {
            const isCustom = modelSelect.value === CUSTOM_MODEL_OPTION;
            if (customModelRow) customModelRow.hidden = !isCustom;
            if (isCustom && customModelInput) customModelInput.focus();
            updateTranslationSummaryLabels();
            updateActionButtonsState();
        });
    }

    if (customModelInput) {
        customModelInput.addEventListener("input", () => {
            updateTranslationSummaryLabels();
            updateActionButtonsState();
        });
    }

    cancelKeyBtn.addEventListener("click", () => {
        if (isBusy) {
            return;
        }
        isEditingKey = false;
        apiKeyInput.value = "";
        renderApiKeyState();
    });

    changeKeyBtn.addEventListener("click", () => {
        if (isBusy) {
            return;
        }
        isEditingKey = true;
        renderApiKeyState();
        animateReveal(apiKeyEntryRow, { y: 6 });
        apiKeyInput.focus();
    });

    apiKeyInput.addEventListener("keydown", (event) => {
        if (event.key === "Enter") {
            event.preventDefault();
            saveKeyBtn.click();
        }
    });

    saveKeyBtn.addEventListener("click", async () => {
        if (isBusy) {
            return;
        }
        const rawKey = apiKeyInput.value;
        setBusy(true);
        showFeedback("Encrypting and saving API key...", "info", { showSpinner: true });

        try {
            const response = await fetch("/api/translate/api-key", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ api_key: rawKey }),
            });

            if (!response.ok) {
                const msg = await readErrorMessage(
                    response,
                    "Could not save the API key."
                );
                showFeedback(msg, "error");
                return;
            }

            const data = await response.json();
            apiKeyInput.value = "";
            apiKeyConfigured = Boolean(data.api_key_configured);
            apiKeySource = data.api_key_source || "saved";
            isEditingKey = false;
            renderApiKeyState();
            refreshOpenRouterBalance();
            triggerSubtleHaptic(10);
            showFeedback("OpenRouter API key saved securely.", "success", {
                autoDismiss: true,
            });
        } catch (_err) {
            showFeedback("Could not reach the local server while saving the key.", "error");
        } finally {
            setBusy(false);
        }
    });

    removeKeyBtn.addEventListener("click", async () => {
        if (isBusy) {
            return;
        }
        setBusy(true);
        try {
            const response = await fetch("/api/translate/api-key", { method: "DELETE" });
            if (!response.ok) {
                showFeedback("Could not remove the saved API key.", "error");
                return;
            }
            const data = await response.json();
            apiKeyConfigured = Boolean(data.api_key_configured);
            apiKeySource = data.api_key_source || "none";
            isEditingKey = !apiKeyConfigured;
            if (typeof data.default_model === "string" && data.default_model.trim()) {
                defaultModelId = data.default_model.trim();
            }
            if (apiKeyStorageNote && data.storage_mode === "local_file") {
                apiKeyStorageNote.textContent =
                    "Stored locally with user-only (0600) permissions. Never stored in code or returned to the browser.";
            }
            if (targetLanguageSelect && Array.isArray(data.languages) && data.languages.length > 0) {
                targetLanguageSelect.replaceChildren();
                data.languages.forEach((lang) => {
                    const opt = document.createElement("option");
                    opt.value = lang.code;
                    opt.textContent = `${lang.name} (${lang.code})`;
                    targetLanguageSelect.appendChild(opt);
                });
            }
            if (modelSelect) {
                const models = Array.isArray(data.models) ? [...data.models] : [];
                if (!models.some((m) => m.id === defaultModelId)) {
                    models.unshift({ id: defaultModelId, label: defaultModelId });
                }
                modelSelect.replaceChildren();
                models.forEach((m) => {
                    const opt = document.createElement("option");
                    opt.value = m.id;
                    opt.textContent = m.label || m.id;
                    modelSelect.appendChild(opt);
                });
                const customOpt = document.createElement("option");
                customOpt.value = CUSTOM_MODEL_OPTION;
                customOpt.textContent = "Custom OpenRouter model ID...";
                modelSelect.appendChild(customOpt);
                modelSelect.value = defaultModelId;
            }
            updateTranslationSummaryLabels();
            renderApiKeyState();
            refreshOpenRouterBalance();
            showFeedback("Saved OpenRouter API key removed.", "info", {
                autoDismiss: true,
            });
        } catch (_err) {
            showFeedback("Could not reach the local server while removing the key.", "error");
        } finally {
            setBusy(false);
        }
    });

    modeOriginalBtn.addEventListener("click", () => {
        if (!isBusy) {
            setMode("original");
        }
    });

    modeTranslateBtn.addEventListener("click", () => {
        if (!isBusy) {
            setMode("translate");
        }
    });

    async function loadFileFromPath(rawPath) {
        const cleaned = (rawPath || "").trim().replace(/^["']|["']$/g, "").trim();
        if (!cleaned) {
            return;
        }
        updateSelectedFileUI(cleaned);
        if (cleaned.toLowerCase().endsWith(".srt")) {
            await performSrtInspect(cleaned);
        } else {
            await performScan(cleaned);
        }
    }

    resetBtn.addEventListener("click", () => {
        if (isBusy) {
            return;
        }
        updateSelectedFileUI("");
        resetTracksView();
        clearFeedback();
        browseBtn.focus();
    });

    browseBtn.addEventListener("click", async () => {
        if (isBusy) {
            return;
        }

        setBusy(true);
        showFeedback("Choose an .mkv or .srt file in the file picker dialog...", "info", {
            showSpinner: true,
        });

        try {
            const response = await fetch("/api/browse", { method: "POST" });
            if (!response.ok) {
                const msg = await readErrorMessage(
                    response,
                    "Could not open the file picker."
                );
                showFeedback(msg, "error");
                return;
            }

            const data = await response.json();
            if (data && data.file_path) {
                await loadFileFromPath(data.file_path);
            } else {
                clearFeedback();
            }
        } catch (_err) {
            showFeedback(
                "Could not reach the local server while opening the file picker.",
                "error"
            );
        } finally {
            setBusy(false);
        }
    });

    extractBtn.addEventListener("click", async () => {
        if (isBusy || !hasSupportedSelectedTrack()) {
            return;
        }

        setBusy(true);
        tracksSection.hidden = true;
        showFeedback(
            `Extracting track #${selectedTrackNumber}. Large MKV files may take a moment...`,
            "info",
            { showSpinner: true }
        );

        try {
            const response = await fetch("/api/extract", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    file_path: selectedFilePath,
                    track_number: selectedTrackNumber,
                }),
            });

            if (!response.ok) {
                tracksSection.hidden = false;
                const msg = await readErrorMessage(
                    response,
                    "Failed to extract subtitles from the selected track."
                );
                showFeedback(msg, "error");
                return;
            }

            const blob = await response.blob();
            const filename = parseDownloadFilename(
                response.headers.get("Content-Disposition")
            );
            const entriesHeader = response.headers.get("X-Subtitle-Entries");

            triggerBlobDownload(blob, filename);
            tracksSection.hidden = false;
            triggerSubtleHaptic(12);
            const entrySummary = entriesHeader ? ` (${entriesHeader} cues)` : "";
            showFeedback(`Saved "${filename}"${entrySummary}.`, "success", {
                autoDismiss: true,
            });
        } catch (_err) {
            tracksSection.hidden = false;
            showFeedback(
                "Could not reach the local server while extracting subtitles.",
                "error"
            );
        } finally {
            setBusy(false);
        }
    });

    translateBtn.addEventListener("click", async () => {
        if (isBusy || !hasReadySubtitleSource() || !apiKeyConfigured) {
            return;
        }

        const isDirectSrt = selectedFileType === "srt";
        const targetLang = getSelectedLanguage();
        const modelId = getSelectedModelId();
        setBusy(true);
        tracksSection.hidden = true;
        usageSummary.hidden = true;
        showFeedback(
            isDirectSrt
                ? `Translating SRT via ${modelId}. Please keep this tab open...`
                : `Translating track #${selectedTrackNumber} via ${modelId}. Please keep this tab open...`,
            "info",
            { showSpinner: true }
        );

        try {
            const endpoint = isDirectSrt ? "/api/translate-srt" : "/api/translate";
            const requestBody = isDirectSrt
                ? {
                    file_path: selectedFilePath,
                    target_language: targetLang,
                    model: modelId,
                }
                : {
                    file_path: selectedFilePath,
                    track_number: selectedTrackNumber,
                    target_language: targetLang,
                    model: modelId,
                };

            const response = await fetch(endpoint, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(requestBody),
            });

            if (!response.ok) {
                tracksSection.hidden = false;
                const msg = await readErrorMessage(
                    response,
                    "Failed to translate subtitles via OpenRouter."
                );
                showFeedback(msg, "error");
                return;
            }

            const blob = await response.blob();
            const filename = parseDownloadFilename(
                response.headers.get("Content-Disposition")
            );
            const entriesHeader = response.headers.get("X-Subtitle-Entries");
            const totalTokens = response.headers.get("X-Tokens-Total");
            const fallbackCues = Number(response.headers.get("X-Translation-Fallback-Cues") || 0);
            const costDisplay = formatCostDisplay(
                response.headers.get("X-Translation-Cost-USD")
            );

            triggerBlobDownload(blob, filename);
            tracksSection.hidden = false;
            showUsageSummary(response.headers);
            refreshOpenRouterBalance();
            triggerSubtleHaptic(12);

            const cueText = entriesHeader ? `${entriesHeader} cues` : "done";
            const tokenText = totalTokens ? ` · ${Number(totalTokens).toLocaleString()} tokens` : "";
            if (fallbackCues > 0) {
                showFeedback(
                    `Saved "${filename}" (${cueText}${tokenText} · Cost: ${costDisplay}). Note: ${fallbackCues} cue(s) kept original text because the model omitted those keys.`,
                    "warning",
                    { autoDismiss: false }
                );
            } else {
                showFeedback(
                    `Translated & saved "${filename}" (${cueText}${tokenText} · Cost: ${costDisplay}).`,
                    "success",
                    { autoDismiss: false }
                );
            }
        } catch (_err) {
            tracksSection.hidden = false;
            showFeedback(
                "Could not reach the local server while translating subtitles.",
                "error"
            );
        } finally {
            setBusy(false);
        }
    });

    function initMatrixRain() {
        const canvas = document.getElementById("matrix-bg");
        if (!canvas || prefersReducedMotion()) {
            return;
        }
        const ctx = canvas.getContext("2d");
        if (!ctx) {
            return;
        }

        const sinhalaChars = [
            "අ", "ආ", "ඉ", "උ", "එ", "ඔ", "ක", "ග", "ත",
            "ද", "න", "ප", "ම", "ය", "ර", "ල", "ව", "ස", "හ",
        ];
        const englishChars = "ABCDEFGHIJKLMNOPQRSTUVWXYZ".split("");
        const timecodeChars = "0123456789:,-".split("");

        const darkQuery = window.matchMedia("(prefers-color-scheme: dark)");
        const fontSize = 15;
        const columnWidth = 22;
        const frameIntervalMs = 55;

        let width = 0;
        let height = 0;
        let columns = 0;
        let drops = [];
        let lastFrameTime = 0;
        let rafId = null;

        function pickChar() {
            const roll = Math.random();
            if (roll < 0.55) {
                return englishChars[Math.floor(Math.random() * englishChars.length)];
            }
            if (roll < 0.80) {
                return sinhalaChars[Math.floor(Math.random() * sinhalaChars.length)];
            }
            return timecodeChars[Math.floor(Math.random() * timecodeChars.length)];
        }

        function resizeCanvas() {
            const dpr = Math.min(window.devicePixelRatio || 1, 2);
            width = window.innerWidth;
            height = window.innerHeight;
            canvas.width = Math.floor(width * dpr);
            canvas.height = Math.floor(height * dpr);
            ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

            columns = Math.ceil(width / columnWidth);
            const nextDrops = new Array(columns);
            for (let i = 0; i < columns; i++) {
                nextDrops[i] = i < drops.length
                    ? drops[i]
                    : Math.floor(Math.random() * -(height / fontSize));
            }
            drops = nextDrops;

            ctx.fillStyle = darkQuery.matches ? "#1C1C1E" : "#F5F5F7";
            ctx.fillRect(0, 0, width, height);
        }

        function drawFrame(now) {
            rafId = window.requestAnimationFrame(drawFrame);
            if (document.hidden || now - lastFrameTime < frameIntervalMs) {
                return;
            }
            lastFrameTime = now;

            const isDark = darkQuery.matches;
            ctx.fillStyle = isDark
                ? "rgba(28, 28, 30, 0.14)"
                : "rgba(245, 245, 247, 0.16)";
            ctx.fillRect(0, 0, width, height);

            ctx.font = `500 ${fontSize}px "Sinhala Sangam MN", "Noto Sans Sinhala", "Inter", monospace`;
            ctx.textAlign = "center";

            const darkTrailPalette = [
                "rgba(10, 132, 255, 0.45)",   // Apple Blue (#0A84FF)
                "rgba(92, 174, 255, 0.36)",   // Apple Light Blue (#5CAEFF)
                "rgba(152, 152, 157, 0.30)",  // Apple Gray (#98989D)
            ];
            const lightTrailPalette = [
                "rgba(0, 122, 255, 0.32)",    // Apple Blue (#007AFF)
                "rgba(0, 98, 204, 0.26)",     // Apple Deep Blue (#0062CC)
                "rgba(110, 110, 115, 0.22)",  // Apple Gray (#6E6E73)
            ];

            const centerHalfWidth = 336; // max-w-2xl (672px) / 2
            const centerLeft = width * 0.5 - centerHalfWidth;
            const centerRight = width * 0.5 + centerHalfWidth;

            for (let i = 0; i < columns; i++) {
                const y = drops[i] * fontSize;
                const x = i * columnWidth + columnWidth * 0.5;
                if (y > 0 && (x < centerLeft || x > centerRight)) {
                    const char = pickChar();
                    ctx.fillStyle = isDark
                        ? darkTrailPalette[i % darkTrailPalette.length]
                        : lightTrailPalette[i % lightTrailPalette.length];
                    ctx.fillText(char, x, y);
                }

                if (y > height && Math.random() > 0.965) {
                    drops[i] = Math.floor(Math.random() * -12);
                } else {
                    drops[i] += 1;
                }
            }
        }

        resizeCanvas();
        window.addEventListener("resize", resizeCanvas, { passive: true });
        if (typeof darkQuery.addEventListener === "function") {
            darkQuery.addEventListener("change", resizeCanvas);
        }
        rafId = window.requestAnimationFrame(drawFrame);

        window.addEventListener("beforeunload", () => {
            if (rafId !== null) {
                window.cancelAnimationFrame(rafId);
            }
        });
    }

    initLucideIcons();
    initSmoothScrollAndMotion();
    initMatrixRain();
    updateSelectedFileUI("");
    setMode("original");
    loadTranslateConfig();
})();
