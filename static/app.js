"use strict";

(() => {
    const SVG_NS = "http://www.w3.org/2000/svg";
    const SUCCESS_DISMISS_MS = 5000;
    const TRANSLATE_MODEL_ID = "deepseek/deepseek-v4.1-flash";

    const navBalancePill = document.getElementById("nav-balance-pill");
    const navBalanceText = document.getElementById("nav-balance-text");
    const selectedFileBox = document.getElementById("selected-file-box");
    const selectedFileIcon = document.getElementById("selected-file-icon");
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

    function updateSelectedFileIcon(isLoaded) {
        if (!selectedFileIcon) {
            return;
        }
        selectedFileIcon.classList.toggle("selected-file-icon--loaded", isLoaded);
        selectedFileIcon.classList.toggle("selected-file-icon--empty", !isLoaded);

        const iconName = isLoaded ? "film" : "captions";
        const iconTag = document.createElement("i");
        iconTag.setAttribute("data-lucide", iconName);
        iconTag.setAttribute("class", "w-5 h-5");
        selectedFileIcon.replaceChildren(iconTag);
        initLucideIcons();

        if (!prefersReducedMotion() && typeof window.gsap !== "undefined") {
            window.gsap.fromTo(
                selectedFileIcon,
                { opacity: 0, scale: 0.9 },
                {
                    opacity: 1,
                    scale: 1,
                    duration: 0.25,
                    ease: "power2.out",
                    clearProps: "transform,opacity",
                }
            );
        }
    }

    function updateSelectedFileUI(filePath) {
        const hadFile = Boolean(selectedFilePath);
        selectedFilePath = filePath || "";
        const hasFile = Boolean(selectedFilePath);

        if (hasFile) {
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
            selectedFilePathEl.textContent = "Click to choose an .mkv or .srt file";
            selectedFilePathEl.removeAttribute("title");
            resetBtn.hidden = true;
            browseBtnLabel.textContent = "Choose MKV or SRT File...";
        }

        if (hadFile !== hasFile) {
            updateSelectedFileIcon(hasFile);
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

    function updateActionButtonsState() {
        const mkvTrackReady = selectedFileType === "mkv" && hasSupportedSelectedTrack();
        extractBtn.disabled = isBusy || !mkvTrackReady;
        translateBtn.disabled = isBusy || !apiKeyConfigured || !hasReadySubtitleSource();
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
            if (apiKeyStorageNote && data.storage_mode === "local_file") {
                apiKeyStorageNote.textContent =
                    "Stored locally with user-only (0600) permissions. Never stored in code or returned to the browser.";
            }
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
            showFeedback(
                `Loaded "${data.file_name}" (${data.cue_count} cues). Ready to translate to Sinhala.`,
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
        const modelUsed = headers.get("X-Translation-Model") || TRANSLATE_MODEL_ID;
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
            if (apiKeyStorageNote && data.storage_mode === "local_file") {
                apiKeyStorageNote.textContent =
                    "Stored locally with user-only (0600) permissions. Never stored in code or returned to the browser.";
            }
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

    resetBtn.addEventListener("click", (event) => {
        event.stopPropagation();
        if (isBusy) {
            return;
        }
        updateSelectedFileUI("");
        resetTracksView();
        clearFeedback();
        browseBtn.focus();
    });

    if (selectedFileBox) {
        attachPointerPress(selectedFileBox, () => isBusy);
        selectedFileBox.addEventListener("click", (event) => {
            if (isBusy || resetBtn.contains(event.target)) {
                return;
            }
            browseBtn.click();
        });
        selectedFileBox.addEventListener("keydown", (event) => {
            if (event.key === "Enter" || event.key === " ") {
                event.preventDefault();
                if (!isBusy) {
                    browseBtn.click();
                }
            }
        });
    }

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
        const modelId = TRANSLATE_MODEL_ID;
        setBusy(true);
        tracksSection.hidden = true;
        usageSummary.hidden = true;
        showFeedback(
            isDirectSrt
                ? `Translating SRT to Sinhala via ${modelId}. Please keep this tab open...`
                : `Translating track #${selectedTrackNumber} via ${modelId}. Please keep this tab open...`,
            "info",
            { showSpinner: true }
        );

        try {
            const endpoint = isDirectSrt ? "/api/translate-srt" : "/api/translate";
            const requestBody = isDirectSrt
                ? {
                    file_path: selectedFilePath,
                    target_language: "si",
                    model: modelId,
                }
                : {
                    file_path: selectedFilePath,
                    track_number: selectedTrackNumber,
                    target_language: "si",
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
        const root = document.getElementById("matrix-bg");
        const canvas = document.getElementById("matrix-bg-canvas");
        if (!root || !canvas) {
            return;
        }
        const context = canvas.getContext("2d", { alpha: false });
        if (!context) {
            return;
        }

        const characters =
            "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZඅඋඔකගතදනපමයවසහ";
        const glyphs = Array.from(characters);
        function getFontSize() {
            return window.innerWidth < 640 ? 10 : 12;
        }

        let safeFontSize = getFontSize();
        const safeDensity = 0.78;
        const safeSpeed = 0.85;
        const safeTrail = 0.91;
        const glow = 5;
        const pointerResponse = true;

        const motionPreference = window.matchMedia("(prefers-reduced-motion: reduce)");

        const palette = {
            background: "#1C1C1E",
            color: "#3A3A3C",
            highlight: "#636366",
        };

        function clamp(value, minimum, maximum) {
            return Math.min(Math.max(value, minimum), maximum);
        }

        function randomFrom(seed) {
            const value = Math.sin(seed * 12.9898 + 78.233) * 43758.5453;
            return value - Math.floor(value);
        }

        function createColumn(index) {
            const seed = index * 47.17 + 11.3;
            const entryPhase = randomFrom(seed + 2.4);
            return {
                head: 1.5 - entryPhase * 10.5,
                seed,
                velocity: 9 + randomFrom(seed + 5.7) * 11,
            };
        }

        function characterAt(seed) {
            const index = Math.floor(randomFrom(seed) * glyphs.length);
            return glyphs[index] ?? glyphs[0] ?? "0";
        }

        const pointer = { active: false, x: 0, y: 0 };
        let columns = [];
        let columnWidth = safeFontSize / safeDensity;
        let frame;
        let lastTime = performance.now();
        let elapsed = 0;
        let frameAccumulator = 0;
        let visible = true;
        let reduceMotion = motionPreference.matches;

        let lastCssWidth = 0;
        let lastCssHeight = 0;

        function getViewportSize() {
            const bounds = root.getBoundingClientRect();
            return {
                width: Math.max(1, Math.round(window.innerWidth || bounds.width)),
                height: Math.max(1, Math.round(window.innerHeight || bounds.height)),
            };
        }

        function resize() {
            root.style.setProperty("--matrix-background", palette.background);
            const viewport = getViewportSize();
            const cssWidth = viewport.width;
            const cssHeight = viewport.height;
            const nextFontSize = getFontSize();
            const fontSizeChanged = nextFontSize !== safeFontSize;
            safeFontSize = nextFontSize;
            if (cssWidth === lastCssWidth && cssHeight === lastCssHeight && !fontSizeChanged && columns.length > 0) {
                return;
            }

            const ratio = Math.min(window.devicePixelRatio || 1, 2);
            const width = Math.max(1, Math.round(cssWidth * ratio));
            const height = Math.max(1, Math.round(cssHeight * ratio));

            let snapshot = null;
            if (columns.length > 0 && canvas.width > 0 && canvas.height > 0) {
                snapshot = document.createElement("canvas");
                snapshot.width = canvas.width;
                snapshot.height = canvas.height;
                const snapCtx = snapshot.getContext("2d");
                if (snapCtx) {
                    snapCtx.drawImage(canvas, 0, 0);
                }
            }

            if (canvas.width !== width || canvas.height !== height) {
                canvas.width = width;
                canvas.height = height;
            }

            context.setTransform(ratio, 0, 0, ratio, 0, 0);
            columnWidth = safeFontSize / safeDensity;
            const count = Math.ceil(cssWidth / columnWidth) + 1;

            if (columns.length === 0) {
                columns = Array.from({ length: count }, (_, index) => createColumn(index));
            } else if (count > columns.length) {
                for (let index = columns.length; index < count; index += 1) {
                    columns.push(createColumn(index));
                }
            } else if (count < columns.length) {
                columns.length = count;
            }

            context.globalAlpha = 1;
            context.fillStyle = palette.background;
            context.fillRect(0, 0, cssWidth, cssHeight);
            if (snapshot) {
                context.drawImage(
                    snapshot,
                    0,
                    0,
                    snapshot.width,
                    snapshot.height,
                    0,
                    0,
                    snapshot.width / ratio,
                    snapshot.height / ratio
                );
            }

            lastCssWidth = cssWidth;
            lastCssHeight = cssHeight;
        }

        function drawStatic() {
            const bounds = getViewportSize();
            context.globalAlpha = 1;
            context.fillStyle = palette.background;
            context.fillRect(0, 0, bounds.width, bounds.height);
            context.font = `500 ${safeFontSize}px "Sinhala Sangam MN", "Noto Sans Sinhala", ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace`;
            context.textAlign = "center";
            context.textBaseline = "middle";

            for (let columnIndex = 0; columnIndex < columns.length; columnIndex += 1) {
                const column = columns[columnIndex];
                if (!column) continue;
                const x = columnIndex * columnWidth + columnWidth * 0.5;
                const staticLength = 10 + Math.floor(randomFrom(column.seed + 8) * 16);

                for (let offset = 0; offset < staticLength; offset += 1) {
                    const row = Math.floor(column.head) - offset;
                    const y = row * safeFontSize;
                    if (y < -safeFontSize || y > bounds.height + safeFontSize) continue;
                    const progress = offset / Math.max(staticLength - 1, 1);
                    const glyph = characterAt(column.seed + row * 2.73);
                    context.globalAlpha = Math.pow(1 - progress, 2.2);
                    context.fillStyle = offset === 0 ? palette.highlight : palette.color;
                    context.shadowColor = palette.color;
                    context.shadowBlur = clamp(glow, 0, 18) * (1 - progress);
                    context.fillText(glyph, x, y);
                }
            }

            context.globalAlpha = 1;
            context.shadowBlur = 0;
        }

        function drawRainTick(deltaSeconds) {
            const bounds = getViewportSize();
            const rows = Math.ceil(bounds.height / safeFontSize);
            const pointerRadius = Math.max(84, safeFontSize * 7.5);

            context.globalAlpha = (1 - safeTrail) * 0.5;
            context.fillStyle = palette.background;
            context.fillRect(0, 0, bounds.width, bounds.height);
            context.font = `500 ${safeFontSize}px "Sinhala Sangam MN", "Noto Sans Sinhala", ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace`;
            context.textAlign = "center";
            context.textBaseline = "middle";

            for (let columnIndex = 0; columnIndex < columns.length; columnIndex += 1) {
                const column = columns[columnIndex];
                if (!column) continue;

                column.head += column.velocity * safeSpeed * deltaSeconds;
                if (column.head > rows + 4) {
                    const reset = createColumn(columnIndex + Math.floor(elapsed * 0.01));
                    column.head = -4 - randomFrom(reset.seed + 9) * rows * 0.5;
                    column.seed = reset.seed;
                    column.velocity = reset.velocity;
                }

                const x = columnIndex * columnWidth + columnWidth * 0.5;
                const y = Math.floor(column.head) * safeFontSize;
                const dx = x - pointer.x;
                const dy = y - pointer.y;
                const distance = Math.hypot(dx, dy);
                const influence =
                    pointerResponse && pointer.active
                        ? Math.max(0, 1 - distance / pointerRadius)
                        : 0;
                const displacement = distance > 0 ? (dx / distance) * influence * 7 : 0;
                const glyph = characterAt(
                    column.seed + Math.floor(column.head) * 2.73 + elapsed * 0.0041
                );

                context.globalAlpha = 0.82 + influence * 0.18;
                context.fillStyle = palette.color;
                context.shadowColor = palette.color;
                context.shadowBlur = clamp(glow, 0, 18) * (0.7 + influence * 0.5);
                context.fillText(glyph, x + displacement, y);
                context.globalAlpha = 0.62 + influence * 0.38;
                context.fillStyle = palette.highlight;
                context.shadowBlur = clamp(glow, 0, 18) * 0.45;
                context.fillText(glyph, x + displacement, y);
            }

            context.globalAlpha = 1;
            context.shadowBlur = 0;
        }

        function tick(time) {
            const deltaSeconds = Math.min((time - lastTime) / 1000, 0.05);
            lastTime = time;
            elapsed += deltaSeconds * 1000;
            frameAccumulator += deltaSeconds;
            if (frameAccumulator >= 0.05) {
                drawRainTick(frameAccumulator);
                frameAccumulator = 0;
            }
            frame =
                visible && !reduceMotion
                    ? window.requestAnimationFrame(tick)
                    : undefined;
        }

        function start() {
            if (frame !== undefined || !visible || reduceMotion) return;
            lastTime = performance.now();
            frame = window.requestAnimationFrame(tick);
        }

        function stop() {
            if (frame === undefined) return;
            window.cancelAnimationFrame(frame);
            frame = undefined;
        }

        function handlePointerMove(event) {
            const bounds = root.getBoundingClientRect();
            pointer.active = true;
            pointer.x = event.clientX - bounds.left;
            pointer.y = event.clientY - bounds.top;
        }

        function handlePointerLeave() {
            pointer.active = false;
        }

        function handleMotionPreference() {
            reduceMotion = motionPreference.matches;
            if (reduceMotion) {
                stop();
                drawStatic();
            } else {
                start();
            }
        }

        function handleResize() {
            resize();
            if (reduceMotion) drawStatic();
            else drawRainTick(0);
        }

        const resizeObserver =
            typeof window.ResizeObserver !== "undefined"
                ? new window.ResizeObserver(handleResize)
                : null;

        const visibilityObserver =
            typeof window.IntersectionObserver !== "undefined"
                ? new window.IntersectionObserver(([entry]) => {
                    visible = Boolean(entry && entry.isIntersecting);
                    if (visible) start();
                    else stop();
                })
                : null;

        resize();
        if (reduceMotion) drawStatic();
        else drawRainTick(0);
        start();

        if (resizeObserver) resizeObserver.observe(root);
        window.addEventListener("resize", handleResize, { passive: true });
        document.addEventListener("fullscreenchange", handleResize);
        if (visibilityObserver) visibilityObserver.observe(root);

        window.addEventListener("pointermove", handlePointerMove, { passive: true });
        document.addEventListener("pointerleave", handlePointerLeave);
        if (typeof motionPreference.addEventListener === "function") {
            motionPreference.addEventListener("change", handleMotionPreference);
        }

        window.addEventListener("beforeunload", () => {
            stop();
            if (resizeObserver) resizeObserver.disconnect();
            if (visibilityObserver) visibilityObserver.disconnect();
            window.removeEventListener("resize", handleResize);
            document.removeEventListener("fullscreenchange", handleResize);
            window.removeEventListener("pointermove", handlePointerMove);
            document.removeEventListener("pointerleave", handlePointerLeave);
        });
    }

    function initCustomCursor() {
        const ring = document.getElementById("custom-cursor-ring");
        const dot = document.getElementById("custom-cursor-dot");
        if (!ring || !dot || prefersReducedMotion()) {
            return;
        }
        const finePointer = window.matchMedia("(hover: hover) and (pointer: fine)");
        if (!finePointer.matches) {
            return;
        }

        const interactiveSelector =
            'a, button, [role="button"], [role="radio"], [role="tab"], input, select, textarea, label';

        let targetX = -100;
        let targetY = -100;
        let ringX = -100;
        let ringY = -100;
        let visible = false;
        let rafId = null;

        document.body.classList.add("has-custom-cursor");

        function updateLoop() {
            ringX += (targetX - ringX) * 0.2;
            ringY += (targetY - ringY) * 0.2;
            ring.style.transform = `translate3d(${ringX}px, ${ringY}px, 0) translate(-50%, -50%)`;
            if (visible) {
                rafId = window.requestAnimationFrame(updateLoop);
            } else {
                rafId = null;
            }
        }

        function onPointerMove(event) {
            targetX = event.clientX;
            targetY = event.clientY;
            dot.style.transform = `translate3d(${targetX}px, ${targetY}px, 0) translate(-50%, -50%)`;

            if (!visible) {
                visible = true;
                ringX = targetX;
                ringY = targetY;
                ring.classList.add("is-visible");
                dot.classList.add("is-visible");
                if (rafId === null) {
                    rafId = window.requestAnimationFrame(updateLoop);
                }
            }

            const isInteractive = Boolean(
                event.target && event.target.closest && event.target.closest(interactiveSelector)
            );
            ring.classList.toggle("is-hover", isInteractive);
        }

        function onPointerLeave() {
            visible = false;
            ring.classList.remove("is-visible", "is-hover", "is-down");
            dot.classList.remove("is-visible", "is-down");
        }

        function onPointerDown() {
            ring.classList.add("is-down");
            dot.classList.add("is-down");
        }

        function onPointerUp() {
            ring.classList.remove("is-down");
            dot.classList.remove("is-down");
        }

        window.addEventListener("pointermove", onPointerMove, { passive: true });
        document.addEventListener("pointerleave", onPointerLeave);
        window.addEventListener("pointerdown", onPointerDown, { passive: true });
        window.addEventListener("pointerup", onPointerUp, { passive: true });
        window.addEventListener("blur", onPointerLeave);
    }

    function initMatrixRain3D() {
        const root = document.getElementById("matrix-bg");
        const existingCanvas = document.getElementById("matrix-bg-canvas");
        if (!root || !existingCanvas || typeof window.THREE === "undefined") {
            return false;
        }

        const THREE = window.THREE;
        let renderer;
        try {
            renderer = new THREE.WebGLRenderer({
                canvas: existingCanvas,
                antialias: true,
                alpha: false,
                powerPreference: "low-power",
            });
        } catch (_err) {
            return false;
        }

        const backgroundHex = 0x1c1c1e;
        const characters = Array.from("0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZඅආඉඊඋඌඑඔකගතදනපමයරලවසහ");
        const fontStack =
            '"Sinhala Sangam MN", "Noto Sans Sinhala", ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace';

        const scene = new THREE.Scene();
        scene.background = new THREE.Color(backgroundHex);
        scene.fog = new THREE.FogExp2(backgroundHex, 0.022);

        const getSize = () => ({
            width: Math.max(1, Math.round(window.innerWidth || root.clientWidth || 1280)),
            height: Math.max(1, Math.round(window.innerHeight || root.clientHeight || 720)),
        });

        const initialSize = getSize();
        renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
        renderer.setSize(initialSize.width, initialSize.height, false);
        root.style.setProperty("--matrix-background", "#1C1C1E");

        const camera = new THREE.PerspectiveCamera(
            58,
            initialSize.width / initialSize.height,
            0.1,
            120
        );
        camera.position.set(0, 0, 26);

        // Pre-render each glyph into a crisp texture so WebGL draws hundreds of 3D sprites smoothly.
        const glyphTextures = characters.map((ch) => {
            const tile = document.createElement("canvas");
            tile.width = 64;
            tile.height = 64;
            const tctx = tile.getContext("2d");
            tctx.clearRect(0, 0, 64, 64);
            tctx.font = `600 40px ${fontStack}`;
            tctx.textAlign = "center";
            tctx.textBaseline = "middle";
            tctx.fillStyle = "#FFFFFF";
            tctx.fillText(ch, 32, 34);
            const tex = new THREE.CanvasTexture(tile);
            tex.needsUpdate = true;
            return tex;
        });

        const streamCount = 68;
        const trailLength = 8;
        const spreadX = 64;
        const spreadY = 38;
        const minZ = -26;
        const maxZ = 14;

        const trailColor = new THREE.Color(0x525257);
        const headColor = new THREE.Color(0x98989d);
        const streams = [];

        for (let s = 0; s < streamCount; s += 1) {
            const x = (Math.random() - 0.5) * spreadX;
            const z = minZ + Math.random() * (maxZ - minZ);
            const headY = (Math.random() - 0.5) * spreadY;
            const speed = 4.2 + Math.random() * 6.5;
            const depthNorm = (z - minZ) / (maxZ - minZ); // 0 far -> 1 near
            const baseScale = 0.72 + depthNorm * 0.52;
            const sprites = [];

            for (let t = 0; t < trailLength; t += 1) {
                const progress = t / (trailLength - 1);
                const mat = new THREE.SpriteMaterial({
                    map: glyphTextures[Math.floor(Math.random() * glyphTextures.length)],
                    color: t === 0 ? headColor : trailColor,
                    transparent: true,
                    opacity: Math.max(0.08, (1 - progress * 0.85) * (0.45 + depthNorm * 0.55)),
                    depthWrite: false,
                });
                const sprite = new THREE.Sprite(mat);
                sprite.position.set(x, headY + t * (1.28 * baseScale), z);
                sprite.scale.set(baseScale, baseScale, 1);
                scene.add(sprite);
                sprites.push(sprite);
            }

            streams.push({
                sprites,
                x,
                z,
                headY,
                speed,
                baseScale,
                swapTimer: Math.random() * 0.35,
            });
        }

        const motionPreference = window.matchMedia("(prefers-reduced-motion: reduce)");
        let reduceMotion = motionPreference.matches;
        let rafId = null;
        let lastTime = performance.now();
        let targetCamX = 0;
        let targetCamY = 0;

        function onPointerMove(event) {
            const size = getSize();
            const nx = event.clientX / size.width - 0.5;
            const ny = event.clientY / size.height - 0.5;
            targetCamX = nx * 4.5;
            targetCamY = -ny * 3.0;
        }

        function onPointerLeave() {
            targetCamX = 0;
            targetCamY = 0;
        }

        function onResize() {
            const size = getSize();
            camera.aspect = size.width / size.height;
            camera.updateProjectionMatrix();
            renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
            renderer.setSize(size.width, size.height, false);
            if (reduceMotion) {
                renderer.render(scene, camera);
            }
        }

        function animate(now) {
            rafId = window.requestAnimationFrame(animate);
            if (document.hidden) {
                lastTime = now;
                return;
            }
            const dt = Math.min((now - lastTime) / 1000, 0.05);
            lastTime = now;

            // Smooth 3D camera parallax toward pointer.
            camera.position.x += (targetCamX - camera.position.x) * 0.05;
            camera.position.y += (targetCamY - camera.position.y) * 0.05;
            camera.lookAt(0, 0, -4);

            for (let i = 0; i < streams.length; i += 1) {
                const stream = streams[i];
                stream.headY -= stream.speed * dt;
                stream.swapTimer -= dt;

                if (stream.swapTimer <= 0) {
                    const idx = Math.floor(Math.random() * stream.sprites.length);
                    stream.sprites[idx].material.map =
                        glyphTextures[Math.floor(Math.random() * glyphTextures.length)];
                    stream.swapTimer = 0.12 + Math.random() * 0.25;
                }

                if (stream.headY - stream.sprites.length * stream.baseScale > spreadY * 0.65) {
                    stream.headY = spreadY * 0.6;
                } else if (stream.headY < -spreadY * 0.68) {
                    stream.headY = spreadY * 0.62 + Math.random() * 8;
                    stream.x = (Math.random() - 0.5) * spreadX;
                }

                for (let t = 0; t < stream.sprites.length; t += 1) {
                    const sprite = stream.sprites[t];
                    sprite.position.x = stream.x;
                    sprite.position.y = stream.headY + t * (1.28 * stream.baseScale);
                }
            }

            renderer.render(scene, camera);
        }

        function onMotionChange() {
            reduceMotion = motionPreference.matches;
            if (reduceMotion) {
                if (rafId !== null) {
                    window.cancelAnimationFrame(rafId);
                    rafId = null;
                }
                renderer.render(scene, camera);
            } else if (rafId === null) {
                lastTime = performance.now();
                rafId = window.requestAnimationFrame(animate);
            }
        }

        window.addEventListener("resize", onResize, { passive: true });
        document.addEventListener("fullscreenchange", onResize);
        window.addEventListener("pointermove", onPointerMove, { passive: true });
        document.addEventListener("pointerleave", onPointerLeave);
        if (typeof motionPreference.addEventListener === "function") {
            motionPreference.addEventListener("change", onMotionChange);
        }

        renderer.render(scene, camera);
        if (!reduceMotion) {
            rafId = window.requestAnimationFrame(animate);
        }

        window.addEventListener("beforeunload", () => {
            if (rafId !== null) {
                window.cancelAnimationFrame(rafId);
            }
            window.removeEventListener("resize", onResize);
            document.removeEventListener("fullscreenchange", onResize);
            window.removeEventListener("pointermove", onPointerMove);
            document.removeEventListener("pointerleave", onPointerLeave);
            glyphTextures.forEach((tex) => tex.dispose());
            renderer.dispose();
        });

        return true;
    }

    initLucideIcons();
    initSmoothScrollAndMotion();
    if (!initMatrixRain3D()) {
        initMatrixRain();
    }
    initCustomCursor();
    updateSelectedFileUI("");
    setMode("original");
    loadTranslateConfig();
})();