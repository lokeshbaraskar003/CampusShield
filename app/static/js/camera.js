// WebRTC Live Camera & Multi-Photo Capture Helper for CampusShield
// Ensures resilient frame capture (auto-wait for video frame + ImageCapture fallback),
// camera switching, and Remove / Recapture workflows for Person, Vehicle, and Extra photos.

let videoStream = null;
let currentFacingMode = 'environment';
let currentDeviceId = null;
let initInProgressPromise = null;

function setCameraStatus(message, tone = 'secondary') {
    const status = document.getElementById('cameraStatus');
    if (!status) return;
    const toneClassMap = {
        success: 'small fw-semibold text-success mt-2 d-block',
        warning: 'small fw-semibold text-warning mt-2 d-block',
        danger: 'small fw-semibold text-danger mt-2 d-block',
        info: 'small fw-semibold text-info mt-2 d-block',
        secondary: 'small text-secondary mt-2 d-block'
    };
    status.className = toneClassMap[tone] || toneClassMap.secondary;
    status.innerHTML = message;
}

function stopWebcam(updateStatus = true) {
    if (videoStream) {
        videoStream.getTracks().forEach(track => track.stop());
        videoStream = null;
    }
    const video = document.getElementById('webcamVideo');
    if (video) {
        if (video.srcObject && video.srcObject.getTracks) {
            video.srcObject.getTracks().forEach(track => track.stop());
        }
        video.srcObject = null;
    }
    const liveBadge = document.getElementById('cameraLiveBadge');
    if (liveBadge) liveBadge.classList.add('d-none');
    const offPlaceholder = document.getElementById('cameraOffPlaceholder');
    if (offPlaceholder) offPlaceholder.classList.remove('d-none');

    if (updateStatus) {
        setCameraStatus('Camera stopped. Click "Start Camera" to resume live capture.', 'secondary');
    }
}

async function populateCameraDevices() {
    const select = document.getElementById('cameraDeviceSelect');
    if (!select || !navigator.mediaDevices || !navigator.mediaDevices.enumerateDevices) return;
    try {
        const devices = await navigator.mediaDevices.enumerateDevices();
        const videoDevices = devices.filter(d => d.kind === 'videoinput');
        select.innerHTML = '';
        if (videoDevices.length <= 1) {
            select.classList.add('d-none');
            return;
        }
        videoDevices.forEach((dev, idx) => {
            const opt = document.createElement('option');
            opt.value = dev.deviceId;
            opt.textContent = dev.label || `Camera ${idx + 1}`;
            if (currentDeviceId && dev.deviceId === currentDeviceId) {
                opt.selected = true;
            }
            select.appendChild(opt);
        });
        select.classList.remove('d-none');
    } catch (e) {
        console.warn('Could not enumerate cameras:', e);
    }
}

function waitForVideoFrame(video, timeoutMs = 2500) {
    return new Promise(resolve => {
        if (!video) {
            resolve(false);
            return;
        }
        if (video.videoWidth > 0 && video.videoHeight > 0 && video.readyState >= 2) {
            resolve(true);
            return;
        }

        let settled = false;
        const finish = (ok) => {
            if (settled) return;
            settled = true;
            video.removeEventListener('loadeddata', checkReady);
            video.removeEventListener('loadedmetadata', checkReady);
            video.removeEventListener('canplay', checkReady);
            video.removeEventListener('playing', checkReady);
            clearTimeout(timer);
            resolve(ok);
        };

        const checkReady = () => {
            if (video.videoWidth > 0 && video.videoHeight > 0) {
                finish(true);
            }
        };

        const timer = setTimeout(() => {
            finish(video.videoWidth > 0 && video.videoHeight > 0);
        }, timeoutMs);

        video.addEventListener('loadeddata', checkReady);
        video.addEventListener('loadedmetadata', checkReady);
        video.addEventListener('canplay', checkReady);
        video.addEventListener('playing', checkReady);
    });
}

async function initWebcam(deviceId = null) {
    const video = document.getElementById('webcamVideo');
    if (!video) return false;

    if (deviceId) {
        currentDeviceId = deviceId;
    }

    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
        if (window.isSecureContext) {
            setCameraStatus('<i class="fa-solid fa-triangle-exclamation me-1"></i> This browser does not support live webcam access.', 'danger');
        } else {
            const httpsUrl = `https://${window.location.hostname}:5443${window.location.pathname}${window.location.search}`;
            setCameraStatus(
                `<div class="p-2 bg-white border border-danger rounded-2 mt-1">` +
                `<div class="text-danger small fw-semibold mb-1"><i class="fa-solid fa-lock me-1"></i> Browser blocked camera on plain HTTP (<code>${window.location.origin}</code>).</div>` +
                `<a href="${httpsUrl}" class="btn btn-danger btn-sm fw-bold"><i class="fa-solid fa-shield-halved me-1"></i> Switch to HTTPS for Live Camera (:5443)</a>` +
                `<div class="text-secondary mt-1" style="font-size: 0.75rem;">If prompted "Not private", click <strong>Advanced &rarr; Proceed</strong> once.</div>` +
                `</div>`,
                'secondary'
            );
        }
        return false;
    }

    if (initInProgressPromise) {
        return initInProgressPromise;
    }

    initInProgressPromise = (async () => {
        stopWebcam(false);
        setCameraStatus('<i class="fa-solid fa-spinner fa-spin me-1"></i> Starting camera...', 'info');

        const primaryConstraints = currentDeviceId
            ? { video: { deviceId: { exact: currentDeviceId }, width: { ideal: 1280 }, height: { ideal: 720 } }, audio: false }
            : { video: { facingMode: { ideal: currentFacingMode }, width: { ideal: 1280 }, height: { ideal: 720 } }, audio: false };

        try {
            let stream;
            try {
                stream = await navigator.mediaDevices.getUserMedia(primaryConstraints);
            } catch (primaryErr) {
                stream = await navigator.mediaDevices.getUserMedia({ video: true, audio: false });
            }

            videoStream = stream;
            video.srcObject = stream;
            video.muted = true;
            video.setAttribute('playsinline', '');
            await video.play().catch(() => {});

            await waitForVideoFrame(video, 2000);

            const activeTrack = stream.getVideoTracks()[0];
            if (activeTrack && activeTrack.getSettings && activeTrack.getSettings().deviceId) {
                currentDeviceId = activeTrack.getSettings().deviceId;
            }

            const liveBadge = document.getElementById('cameraLiveBadge');
            if (liveBadge) liveBadge.classList.remove('d-none');
            const offPlaceholder = document.getElementById('cameraOffPlaceholder');
            if (offPlaceholder) offPlaceholder.classList.add('d-none');

            const dims = (video.videoWidth && video.videoHeight)
                ? ` (${video.videoWidth}×${video.videoHeight})`
                : '';
            setCameraStatus(`<i class="fa-solid fa-circle-check me-1"></i> Camera active${dims}! Click Capture buttons below to take live photos.`, 'success');
            await populateCameraDevices();
            return true;
        } catch (err) {
            console.warn('Webcam access error:', err);
            let reason = 'Webcam not available or permission denied.';
            if (err.name === 'NotAllowedError' || err.name === 'PermissionDeniedError') {
                reason = 'Camera permission denied. Allow camera access in your browser site settings and click Start Camera.';
            } else if (err.name === 'NotFoundError' || err.name === 'DevicesNotFoundError') {
                reason = 'No webcam detected on this device. Connect a webcam and click Start Camera.';
            } else if (err.name === 'NotReadableError' || err.name === 'TrackStartError') {
                reason = 'Camera is currently in use by another application or tab. Close it and click Start Camera.';
            }
            setCameraStatus(`<i class="fa-solid fa-circle-exclamation me-1"></i> ${reason}`, 'danger');
            return false;
        } finally {
            initInProgressPromise = null;
        }
    })();

    return initInProgressPromise;
}

function switchCamera() {
    currentDeviceId = null;
    currentFacingMode = currentFacingMode === 'environment' ? 'user' : 'environment';
    return initWebcam();
}

function selectCameraDevice(deviceId) {
    if (!deviceId) return;
    return initWebcam(deviceId);
}

async function captureFrameDataUrl() {
    const video = document.getElementById('webcamVideo');
    const canvas = document.getElementById('webcamCanvas') || document.createElement('canvas');
    if (!video) {
        setCameraStatus('<i class="fa-solid fa-triangle-exclamation me-1"></i> Webcam video element not found.', 'danger');
        return null;
    }

    let activeStream = videoStream || video.srcObject;
    const hasLiveTrack = activeStream && activeStream.getVideoTracks && activeStream.getVideoTracks().some(t => t.readyState === 'live');
    if (!hasLiveTrack) {
        const started = await initWebcam();
        if (!started) return null;
        activeStream = videoStream || video.srcObject;
    }

    if (video.paused) {
        await video.play().catch(() => {});
    }

    // Ensure at least one decoded frame is ready
    if (!video.videoWidth || !video.videoHeight || video.readyState < 2) {
        await waitForVideoFrame(video, 2500);
    }

    try {
        if (video.videoWidth > 0 && video.videoHeight > 0) {
            const maxWidth = 1280;
            const rawW = video.videoWidth;
            const rawH = video.videoHeight;
            const scale = rawW > maxWidth ? (maxWidth / rawW) : 1;

            canvas.width = Math.round(rawW * scale);
            canvas.height = Math.round(rawH * scale);
            const context = canvas.getContext('2d');
            context.drawImage(video, 0, 0, canvas.width, canvas.height);

            const dataUrl = canvas.toDataURL('image/jpeg', 0.88);
            if (dataUrl && dataUrl.startsWith('data:image') && dataUrl.length > 100) {
                return dataUrl;
            }
        }

        // Hardware fallback using Web ImageCapture API if supported
        const track = activeStream && activeStream.getVideoTracks ? activeStream.getVideoTracks()[0] : null;
        if (track && typeof ImageCapture !== 'undefined') {
            const ic = new ImageCapture(track);
            const bitmap = await ic.grabFrame();
            const maxWidth = 1280;
            const scale = bitmap.width > maxWidth ? (maxWidth / bitmap.width) : 1;
            canvas.width = Math.round(bitmap.width * scale);
            canvas.height = Math.round(bitmap.height * scale);
            const context = canvas.getContext('2d');
            context.drawImage(bitmap, 0, 0, canvas.width, canvas.height);
            if (bitmap.close) bitmap.close();
            const fallbackUrl = canvas.toDataURL('image/jpeg', 0.88);
            if (fallbackUrl && fallbackUrl.startsWith('data:image') && fallbackUrl.length > 100) {
                return fallbackUrl;
            }
        }
    } catch (err) {
        console.error('Frame capture error:', err);
        setCameraStatus(`<i class="fa-solid fa-circle-exclamation me-1"></i> Capture failed: ${err.message || err}. Click Start Camera and try again.`, 'danger');
        return null;
    }

    setCameraStatus('<i class="fa-solid fa-triangle-exclamation me-1"></i> Camera stream has no active video frame yet. Wait 1 second or click <strong>Start Camera</strong> and try again.', 'warning');
    return null;
}

// Backward-compatible single snapshot function (used by auth/register.html)
async function captureSnapshot(targetInputId = 'photoUrlInput', targetPreviewId = 'capturedPhotoPreview') {
    const dataUrl = await captureFrameDataUrl();
    if (!dataUrl) return null;

    const photoInput = document.getElementById(targetInputId);
    const previewImg = document.getElementById(targetPreviewId);
    if (photoInput) photoInput.value = dataUrl;
    if (previewImg) {
        previewImg.src = dataUrl;
        previewImg.classList.remove('d-none');
    }
    return dataUrl;
}

function applySlotCapture(config, dataUrl, badgeText, statusMessage) {
    const hiddenInput = document.getElementById(config.inputId);
    const fileInput = config.fileInputId ? document.getElementById(config.fileInputId) : null;
    const previewImg = document.getElementById(config.previewId);
    const emptyBox = config.emptyId ? document.getElementById(config.emptyId) : null;
    const badgeEl = config.badgeId ? document.getElementById(config.badgeId) : null;
    const actionsEl = config.actionsId ? document.getElementById(config.actionsId) : null;
    const captureBtn = config.captureBtnId ? document.getElementById(config.captureBtnId) : null;

    if (hiddenInput) hiddenInput.value = dataUrl;
    if (fileInput) fileInput.value = '';
    if (previewImg) {
        previewImg.src = dataUrl;
        previewImg.classList.remove('d-none');
    }
    if (emptyBox) emptyBox.classList.add('d-none');
    if (actionsEl) actionsEl.classList.remove('d-none');
    if (captureBtn) captureBtn.classList.add('d-none');
    if (badgeEl) {
        badgeEl.textContent = badgeText;
        badgeEl.className = 'badge bg-success';
    }
    setCameraStatus(statusMessage, 'success');
}

async function captureToSlot(config) {
    const dataUrl = await captureFrameDataUrl();
    if (!dataUrl) return;
    applySlotCapture(
        config,
        dataUrl,
        'Captured',
        `<i class="fa-solid fa-check me-1"></i> ${config.label || 'Photo'} captured from live camera!`
    );
}

function clearPhotoSlot(config) {
    const hiddenInput = document.getElementById(config.hiddenInputId);
    const fileInput = config.fileInputId ? document.getElementById(config.fileInputId) : null;
    const previewImg = document.getElementById(config.previewId);
    const emptyBox = config.emptyId ? document.getElementById(config.emptyId) : null;
    const badgeEl = config.badgeId ? document.getElementById(config.badgeId) : null;
    const actionsEl = config.actionsId ? document.getElementById(config.actionsId) : null;
    const captureBtn = config.captureBtnId ? document.getElementById(config.captureBtnId) : null;

    if (hiddenInput) hiddenInput.value = '';
    if (fileInput) fileInput.value = '';
    if (previewImg) {
        previewImg.src = '';
        previewImg.classList.add('d-none');
    }
    if (emptyBox) emptyBox.classList.remove('d-none');
    if (actionsEl) actionsEl.classList.add('d-none');
    if (captureBtn) captureBtn.classList.remove('d-none');
    if (badgeEl) {
        badgeEl.textContent = config.required ? 'Required' : 'Optional';
        badgeEl.className = config.required ? 'badge bg-danger' : 'badge bg-secondary';
    }
    setCameraStatus(`<i class="fa-solid fa-trash-can me-1"></i> ${config.label || 'Photo'} removed.`, 'secondary');
}

async function recaptureSlot(config) {
    const dataUrl = await captureFrameDataUrl();
    if (!dataUrl) return;
    applySlotCapture(
        config,
        dataUrl,
        'Recaptured',
        `<i class="fa-solid fa-rotate-right me-1"></i> ${config.label || 'Photo'} recaptured from live camera!`
    );
}

async function addExtraWebcamPhoto() {
    const dataUrl = await captureFrameDataUrl();
    if (!dataUrl) return;

    const grid = document.getElementById('extraWebcamPreviewGrid');
    if (!grid) return;

    const item = document.createElement('div');
    item.className = 'position-relative border rounded-3 overflow-hidden bg-light shadow-sm';
    item.style.width = '112px';
    item.style.height = '112px';

    const hidden = document.createElement('input');
    hidden.type = 'hidden';
    hidden.name = 'extra_photo_data';
    hidden.value = dataUrl;

    const img = document.createElement('img');
    img.src = dataUrl;
    img.alt = 'Extra Live Photo';
    img.style.width = '100%';
    img.style.height = '100%';
    img.style.objectFit = 'cover';

    const recaptureBtn = document.createElement('button');
    recaptureBtn.type = 'button';
    recaptureBtn.className = 'btn btn-warning btn-sm position-absolute top-0 start-0 m-1 px-1 py-0';
    recaptureBtn.innerHTML = '<i class="fa-solid fa-rotate-right"></i>';
    recaptureBtn.title = 'Recapture this photo';
    recaptureBtn.onclick = async function () {
        const newFrame = await captureFrameDataUrl();
        if (!newFrame) return;
        hidden.value = newFrame;
        img.src = newFrame;
        setCameraStatus('<i class="fa-solid fa-rotate-right me-1"></i> Additional live photo recaptured.', 'success');
    };

    const removeBtn = document.createElement('button');
    removeBtn.type = 'button';
    removeBtn.className = 'btn btn-danger btn-sm position-absolute top-0 end-0 m-1 px-1 py-0';
    removeBtn.innerHTML = '<i class="fa-solid fa-xmark"></i>';
    removeBtn.title = 'Remove photo';
    removeBtn.onclick = function () {
        item.remove();
        updateExtraPhotoCount();
    };

    item.appendChild(hidden);
    item.appendChild(img);
    item.appendChild(recaptureBtn);
    item.appendChild(removeBtn);
    grid.appendChild(item);

    updateExtraPhotoCount();
    setCameraStatus('<i class="fa-solid fa-check me-1"></i> Added additional live photo to gallery.', 'success');
}

function clearAllExtraPhotos() {
    const webcamGrid = document.getElementById('extraWebcamPreviewGrid');
    if (webcamGrid) webcamGrid.innerHTML = '';
    updateExtraPhotoCount();
    setCameraStatus('<i class="fa-solid fa-trash-can me-1"></i> Cleared additional live photos.', 'secondary');
}

function updateExtraPhotoCount() {
    const badge = document.getElementById('extraPhotosBadge');
    const emptyMsg = document.getElementById('extraPhotosEmpty');
    const camCount = document.querySelectorAll('#extraWebcamPreviewGrid input[name="extra_photo_data"]').length;

    if (badge) {
        badge.textContent = camCount > 0 ? `${camCount} Added` : 'Optional';
        badge.className = camCount > 0 ? 'badge bg-success' : 'badge bg-secondary';
    }
    if (emptyMsg) {
        emptyMsg.classList.toggle('d-none', camCount > 0);
    }
}

window.addEventListener('pagehide', () => stopWebcam(false));
window.addEventListener('beforeunload', () => stopWebcam(false));
