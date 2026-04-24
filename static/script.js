/* =====================================================
   Portfolio Agent — Upload UI Logic
   Handles file upload, form submission, preview, download
   ===================================================== */

(function () {
    'use strict';

    // ---- DOM Elements ----
    const dropzone = document.getElementById('dropzone');
    const fileInput = document.getElementById('fileInput');
    const fileInfo = document.getElementById('fileInfo');
    const fileName = document.getElementById('fileName');
    const removeFile = document.getElementById('removeFile');
    const contextInput = document.getElementById('contextInput');
    const submitBtn = document.getElementById('submitBtn');
    const uploadForm = document.getElementById('uploadForm');
    const uploadCard = document.getElementById('uploadCard');
    const loadingCard = document.getElementById('loadingCard');
    const resultCard = document.getElementById('resultCard');
    const errorCard = document.getElementById('errorCard');
    const previewBtn = document.getElementById('previewBtn');
    const downloadBtn = document.getElementById('downloadBtn');
    const newBtn = document.getElementById('newBtn');
    const retryBtn = document.getElementById('retryBtn');
    const previewContainer = document.getElementById('previewContainer');
    const previewFrame = document.getElementById('previewFrame');
    const previewClose = document.getElementById('previewClose');
    const loadingTitle = document.getElementById('loadingTitle');
    const loadingText = document.getElementById('loadingText');
    const progressBar = document.getElementById('progressBar');
    const errorText = document.getElementById('errorText');

    // State
    let selectedFile = null;
    let portfolioHtml = null;
    let progressInterval = null;

    // ---- Step Management ----
    function setStep(step) {
        const steps = document.querySelectorAll('.step');
        const connectors = document.querySelectorAll('.step__connector');

        steps.forEach((s, i) => {
            const stepNum = i + 1;
            s.classList.remove('active', 'done');
            if (stepNum < step) s.classList.add('done');
            else if (stepNum === step) s.classList.add('active');
        });

        connectors.forEach((c, i) => {
            c.classList.toggle('done', i + 1 < step);
        });
    }

    // ---- File Selection ----
    function handleFileSelect(file) {
        const allowed = ['.pdf', '.docx', '.txt'];
        const ext = '.' + file.name.split('.').pop().toLowerCase();

        if (!allowed.includes(ext)) {
            showError('Unsupported file type. Please upload a PDF, DOCX, or TXT file.');
            return;
        }

        if (file.size > 10 * 1024 * 1024) {
            showError('File too large. Maximum size is 10MB.');
            return;
        }

        selectedFile = file;
        fileName.textContent = file.name;
        fileInfo.style.display = '';
        dropzone.querySelector('.dropzone__content').style.display = 'none';
        dropzone.classList.add('has-file');
        submitBtn.disabled = false;
    }

    function clearFile() {
        selectedFile = null;
        fileInput.value = '';
        fileInfo.style.display = 'none';
        dropzone.querySelector('.dropzone__content').style.display = '';
        dropzone.classList.remove('has-file');
        submitBtn.disabled = true;
    }

    // ---- Drag & Drop ----
    ['dragenter', 'dragover', 'dragleave', 'drop'].forEach((event) => {
        dropzone.addEventListener(event, (e) => {
            e.preventDefault();
            e.stopPropagation();
        });
    });

    ['dragenter', 'dragover'].forEach((event) => {
        dropzone.addEventListener(event, () => dropzone.classList.add('dragover'));
    });

    ['dragleave', 'drop'].forEach((event) => {
        dropzone.addEventListener(event, () => dropzone.classList.remove('dragover'));
    });

    dropzone.addEventListener('drop', (e) => {
        const files = e.dataTransfer.files;
        if (files.length > 0) handleFileSelect(files[0]);
    });

    dropzone.addEventListener('click', () => {
        if (!selectedFile) fileInput.click();
    });

    fileInput.addEventListener('change', (e) => {
        if (e.target.files.length > 0) handleFileSelect(e.target.files[0]);
    });

    removeFile.addEventListener('click', (e) => {
        e.stopPropagation();
        clearFile();
    });

    // ---- Loading Progress Simulation ----
    const loadingStages = [
        { progress: 15, title: 'Reading Your Resume...', text: 'Extracting text from your document' },
        { progress: 35, title: 'Analyzing Content...', text: 'AI is parsing your professional experience' },
        { progress: 55, title: 'Extracting Skills & Projects...', text: 'Identifying your technical expertise and achievements' },
        { progress: 75, title: 'Designing Your Portfolio...', text: 'Creating a stunning layout for your profile' },
        { progress: 90, title: 'Almost There...', text: 'Polishing the final design with animations' },
    ];

    function startProgress() {
        let stageIndex = 0;
        progressBar.style.width = '5%';

        progressInterval = setInterval(() => {
            if (stageIndex < loadingStages.length) {
                const stage = loadingStages[stageIndex];
                progressBar.style.width = stage.progress + '%';
                loadingTitle.textContent = stage.title;
                loadingText.textContent = stage.text;
                stageIndex++;
            }
        }, 2500);
    }

    function stopProgress() {
        clearInterval(progressInterval);
        progressBar.style.width = '100%';
    }

    // ---- View Management ----
    function showView(viewId) {
        [uploadCard, loadingCard, resultCard, errorCard].forEach((card) => {
            card.style.display = 'none';
        });
        document.getElementById(viewId).style.display = '';
    }

    function showError(message) {
        errorText.textContent = message;
        showView('errorCard');
        setStep(1);
    }

    // ---- Form Submission ----
    uploadForm.addEventListener('submit', async (e) => {
        e.preventDefault();
        if (!selectedFile) return;

        // Show loading
        showView('loadingCard');
        setStep(2);
        startProgress();
        previewContainer.style.display = 'none';

        try {
            // Build form data
            const formData = new FormData();
            formData.append('file', selectedFile);
            formData.append('context', contextInput.value);

            // Call preview API
            const response = await fetch('/api/preview', {
                method: 'POST',
                body: formData,
            });

            if (!response.ok) {
                const err = await response.json().catch(() => ({}));
                throw new Error(err.detail || `Server error: ${response.status}`);
            }

            portfolioHtml = await response.text();
            stopProgress();

            // Show result
            setTimeout(() => {
                showView('resultCard');
                setStep(3);
            }, 500);

        } catch (err) {
            stopProgress();
            showError(err.message || 'Failed to generate portfolio. Please try again.');
        }
    });

    // ---- Preview ----
    previewBtn.addEventListener('click', () => {
        if (!portfolioHtml) return;
        previewContainer.style.display = '';
        const doc = previewFrame.contentDocument || previewFrame.contentWindow.document;
        doc.open();
        doc.write(portfolioHtml);
        doc.close();
        previewContainer.scrollIntoView({ behavior: 'smooth', block: 'start' });
    });

    previewClose.addEventListener('click', () => {
        previewContainer.style.display = 'none';
    });

    // ---- Download ----
    downloadBtn.addEventListener('click', async () => {
        if (!selectedFile) return;

        downloadBtn.disabled = true;
        downloadBtn.querySelector('span').textContent = 'Downloading...';

        try {
            const formData = new FormData();
            formData.append('file', selectedFile);
            formData.append('context', contextInput.value);

            const response = await fetch('/api/generate', {
                method: 'POST',
                body: formData,
            });

            if (!response.ok) {
                const err = await response.json().catch(() => ({}));
                throw new Error(err.detail || 'Download failed');
            }

            const blob = await response.blob();
            const url = URL.createObjectURL(blob);

            // Extract filename from Content-Disposition or use default
            const disposition = response.headers.get('Content-Disposition');
            let downloadName = 'portfolio.zip';
            if (disposition) {
                const match = disposition.match(/filename="?(.+?)"?$/);
                if (match) downloadName = match[1];
            }

            const a = document.createElement('a');
            a.href = url;
            a.download = downloadName;
            document.body.appendChild(a);
            a.click();
            document.body.removeChild(a);
            URL.revokeObjectURL(url);

        } catch (err) {
            alert('Download failed: ' + err.message);
        } finally {
            downloadBtn.disabled = false;
            downloadBtn.querySelector('span').textContent = 'Download ZIP';
        }
    });

    // ---- New / Retry ----
    newBtn.addEventListener('click', resetAll);
    retryBtn.addEventListener('click', resetAll);

    function resetAll() {
        clearFile();
        contextInput.value = '';
        portfolioHtml = null;
        previewContainer.style.display = 'none';
        showView('uploadCard');
        setStep(1);
    }

    // ---- Initialize ----
    setStep(1);
})();
