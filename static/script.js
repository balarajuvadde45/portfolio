/* ============================================================
   Portfolio Agent — Split Layout Logic
   Sidebar history + modal upload + auto-preview
   ============================================================ */

(function () {
    'use strict';

    // ---- DOM ----
    const sidebar = document.getElementById('sidebar');
    const sidebarToggle = document.getElementById('sidebarToggle');
    const uploadBtn = document.getElementById('uploadBtn');
    const emptyUploadBtn = document.getElementById('emptyUploadBtn');
    const uploadModal = document.getElementById('uploadModal');
    const modalClose = document.getElementById('modalClose');
    const uploadForm = document.getElementById('uploadForm');
    const dropzone = document.getElementById('dropzone');
    const dropzoneContent = document.getElementById('dropzoneContent');
    const fileInput = document.getElementById('fileInput');
    const fileInfo = document.getElementById('fileInfo');
    const fileNameEl = document.getElementById('fileName');
    const removeFile = document.getElementById('removeFile');
    const contextInput = document.getElementById('contextInput');
    const generateBtn = document.getElementById('generateBtn');
    const emptyState = document.getElementById('emptyState');
    const loadingState = document.getElementById('loadingState');
    const loadingTitle = document.getElementById('loadingTitle');
    const loadingText = document.getElementById('loadingText');
    const progressBar = document.getElementById('progressBar');
    const previewFrame = document.getElementById('previewFrame');
    const topbarTitle = document.getElementById('topbarTitle');
    const topbarActions = document.getElementById('topbarActions');
    const downloadBtn = document.getElementById('downloadBtn');
    const historyList = document.getElementById('historyList');
    const errorToast = document.getElementById('errorToast');
    const errorText = document.getElementById('errorText');
    const templateSelection = document.getElementById('templateSelection');
    const templateGrid = document.getElementById('templateGrid');
    const templateGenerate = document.getElementById('templateGenerate');
    const templateBack = document.getElementById('templateBack');
    const templateReset = document.getElementById('templateReset');
    const selectedFileNameLabel = document.getElementById('selectedFileName');
    const templateKeyInput = document.getElementById('templateKeyInput');

    let selectedFile = null;
    let activePortfolioId = null;
    let progressInterval = null;
    let selectedTemplateName = null;

    const HISTORY_KEY = 'portfolio_agent_history';

    // ================================================
    // HISTORY (localStorage)
    // ================================================
    function getHistory() {
        try {
            return JSON.parse(localStorage.getItem(HISTORY_KEY) || '[]');
        } catch { return []; }
    }

    function saveHistory(history) {
        localStorage.setItem(HISTORY_KEY, JSON.stringify(history));
    }

    function addToHistory(item) {
        const history = getHistory();
        // Prevent duplicates
        const filtered = history.filter(h => h.portfolioId !== item.portfolioId);
        filtered.unshift(item);
        // Keep last 50
        if (filtered.length > 50) filtered.length = 50;
        saveHistory(filtered);
        renderHistory();
    }

    function renderHistory() {
        const history = getHistory();

        if (history.length === 0) {
            historyList.innerHTML = '<div class="history-empty">No portfolios yet.<br>Upload a resume to get started.</div>';
            return;
        }

        historyList.innerHTML = history.map(item => `
            <button class="history-item ${item.portfolioId === activePortfolioId ? 'active' : ''}"
                    data-id="${item.portfolioId}" title="${item.name} — ${item.title || ''}">
                <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/></svg>
                <span class="history-item-text">${item.name}</span>
            </button>
        `).join('');

        // Click handlers
        historyList.querySelectorAll('.history-item').forEach(btn => {
            btn.addEventListener('click', () => {
                const id = btn.dataset.id;
                loadPortfolio(id);
                const item = history.find(h => h.portfolioId === id);
                if (item) setActiveView(item.name, id);
            });
        });
    }

    // ================================================
    // LOAD PORTFOLIO INTO PREVIEW
    // ================================================
    function loadPortfolio(portfolioId) {
        activePortfolioId = portfolioId;
        emptyState.style.display = 'none';
        loadingState.style.display = 'none';
        previewFrame.style.display = '';
        previewFrame.src = `/portfolio/${portfolioId}/`;
        renderHistory(); // update active state
    }

    function setActiveView(name, portfolioId) {
        activePortfolioId = portfolioId;
        topbarTitle.textContent = name;
        topbarActions.style.display = '';
    }

    // ================================================
    // MODAL
    // ================================================
    function openModal() {
        uploadModal.style.display = '';
        clearFile();
    }

    function closeModal() {
        uploadModal.style.display = 'none';
    }

    uploadBtn.addEventListener('click', openModal);
    emptyUploadBtn.addEventListener('click', openModal);
    modalClose.addEventListener('click', closeModal);
    uploadModal.addEventListener('click', (e) => {
        if (e.target === uploadModal) closeModal();
    });
    document.addEventListener('keydown', (e) => {
        if (e.key === 'Escape' && uploadModal.style.display !== 'none') closeModal();
    });

    // ================================================
    // SIDEBAR TOGGLE
    // ================================================
    sidebarToggle.addEventListener('click', () => {
        sidebar.classList.toggle('collapsed');
    });

    // ================================================
    // FILE HANDLING
    // ================================================
    function handleFile(file) {
        const allowed = ['.pdf', '.docx', '.txt'];
        const ext = '.' + file.name.split('.').pop().toLowerCase();
        if (!allowed.includes(ext)) { showError('Unsupported file type. Use PDF, DOCX, or TXT.'); return; }
        if (file.size > 10 * 1024 * 1024) { showError('File too large (max 10MB).'); return; }
        selectedFile = file;
        fileNameEl.textContent = file.name;
        fileInfo.style.display = '';
        dropzoneContent.style.display = 'none';
        dropzone.classList.add('has-file');
        generateBtn.disabled = false;
    }

    function clearFile() {
        selectedFile = null;
        fileInput.value = '';
        fileInfo.style.display = 'none';
        dropzoneContent.style.display = '';
        dropzone.classList.remove('has-file');
        generateBtn.disabled = true;
    }

    // Drag & Drop
    ['dragenter', 'dragover', 'dragleave', 'drop'].forEach(e =>
        dropzone.addEventListener(e, ev => { ev.preventDefault(); ev.stopPropagation(); })
    );
    ['dragenter', 'dragover'].forEach(e =>
        dropzone.addEventListener(e, () => dropzone.classList.add('dragover'))
    );
    ['dragleave', 'drop'].forEach(e =>
        dropzone.addEventListener(e, () => dropzone.classList.remove('dragover'))
    );
    dropzone.addEventListener('drop', e => { if (e.dataTransfer.files.length) handleFile(e.dataTransfer.files[0]); });
    dropzone.addEventListener('click', () => { if (!selectedFile) fileInput.click(); });
    fileInput.addEventListener('change', e => { if (e.target.files.length) handleFile(e.target.files[0]); });
    removeFile.addEventListener('click', e => { e.stopPropagation(); clearFile(); });

    // ================================================
    // LOADING PROGRESS
    // ================================================
    const stages = [
        { p: 10, t: 'Analyzing Resume...', s: 'AI is extracting your professional data' },
        { p: 35, t: 'Extracting Data...', s: 'Parsing skills, experience, and projects' },
        { p: 60, t: 'Designing Theme...', s: 'Choosing the perfect colors and fonts for you' },
        { p: 80, t: 'Rendering Portfolio...', s: 'Building your interactive website with GSAP & particles' },
        { p: 92, t: 'Almost Done...', s: 'Saving files and preparing preview' },
    ];

    function startProgress() {
        let i = 0;
        progressBar.style.width = '3%';
        progressInterval = setInterval(() => {
            if (i < stages.length) {
                progressBar.style.width = stages[i].p + '%';
                loadingTitle.textContent = stages[i].t;
                loadingText.textContent = stages[i].s;
                i++;
            }
        }, 3500);
    }

    function stopProgress() {
        clearInterval(progressInterval);
        progressBar.style.width = '100%';
    }

    // ================================================
    // ERROR TOAST
    // ================================================
    function showError(msg) {
        errorText.textContent = msg;
        errorToast.style.display = '';
        setTimeout(() => { errorToast.style.display = 'none'; }, 5000);
    }

    // ================================================
    // FORM SUBMIT → SHOW TEMPLATE SELECTION
    // ================================================
    uploadForm.addEventListener('submit', async (e) => {
        e.preventDefault();
        if (!selectedFile) return;

        closeModal();
        emptyState.style.display = 'none';
        previewFrame.style.display = 'none';
        templateSelection.style.display = '';
        selectedFileNameLabel.textContent = selectedFile.name;

        try {
            const res = await fetch('/api/templates');
            if (!res.ok) throw new Error('Failed to fetch templates');

            const templates = await res.json();
            displayTemplates(templates);
        } catch (err) {
            showError('Failed to load templates. Please try again.');
            templateSelection.style.display = 'none';
            emptyState.style.display = '';
        }
    });

    // ================================================
    // DISPLAY TEMPLATES
    // ================================================
    function displayTemplates(templates) {
        selectedTemplateName = null;
        templateGrid.innerHTML = templates.map(t => `
            <div class="template-card" data-key="${t.key}">
                <div class="template-preview">
                    ${t.preview_url ? `<img src="${t.preview_url}" alt="${t.name} preview" loading="lazy" onerror="this.style.display='none'">` : ''}
                    <span>${t.category}</span>
                </div>
                <div class="template-card-body">
                    <div class="template-name">${t.name}</div>
                    <div class="template-category">${t.category}</div>
                    <p class="template-description-card">${t.description}</p>
                </div>
            </div>
        `).join('');

        templateGrid.querySelectorAll('.template-card').forEach(card => {
            card.addEventListener('click', () => {
                templateGrid.querySelectorAll('.template-card').forEach(c => c.classList.remove('selected'));
                card.classList.add('selected');
                selectedTemplateName = card.dataset.key;
                templateGenerate.disabled = false;
            });
        });

        const firstCard = templateGrid.querySelector('.template-card');
        if (firstCard) {
            firstCard.classList.add('selected');
            selectedTemplateName = firstCard.dataset.key;
            templateGenerate.disabled = false;
        }
    }

    // ================================================
    // TEMPLATE SELECTION HANDLERS
    // ================================================
    templateGenerate.addEventListener('click', async () => {
        if (!selectedTemplateName || !selectedFile) {
            showError('Please select a template');
            return;
        }

        templateKeyInput.value = selectedTemplateName;
        templateSelection.style.display = 'none';
        loadingState.style.display = '';
        topbarActions.style.display = 'none';
        startProgress();

        try {
            const formData = new FormData();
            formData.append('file', selectedFile);
            formData.append('context', contextInput.value);
            formData.append('template_key', selectedTemplateName);

            const res = await fetch('/api/generate', { method: 'POST', body: formData });
            if (!res.ok) {
                const err = await res.json().catch(() => ({}));
                throw new Error(err.detail || `Error: ${res.status}`);
            }

            const data = await res.json();
            stopProgress();
            addToHistory({
                portfolioId: data.portfolio_id,
                name: data.name || 'Portfolio',
                templateKey: selectedTemplateName,
                date: new Date().toISOString()
            });

            setTimeout(() => {
                loadPortfolio(data.portfolio_id);
                setActiveView(data.name || 'Portfolio', data.portfolio_id);
            }, 400);
        } catch (err) {
            stopProgress();
            loadingState.style.display = 'none';
            templateSelection.style.display = '';
            showError(err.message || 'Failed to generate portfolio.');
        }
    });

    templateBack.addEventListener('click', () => {
        templateSelection.style.display = 'none';
        openModal();
    });

    templateReset.addEventListener('click', () => {
        templateSelection.style.display = 'none';
        openModal();
    });

    // ================================================
    // DOWNLOAD
    // ================================================
    downloadBtn.addEventListener('click', async () => {
        if (!activePortfolioId) return;
        downloadBtn.disabled = true;
        downloadBtn.querySelector('span').textContent = 'Downloading...';

        try {
            const res = await fetch(`/api/download/${activePortfolioId}`);
            if (!res.ok) throw new Error('Download failed');

            const blob = await res.blob();
            const url = URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = `portfolio_${activePortfolioId}.zip`;
            document.body.appendChild(a);
            a.click();
            document.body.removeChild(a);
            URL.revokeObjectURL(url);
        } catch (err) {
            showError('Download failed. Please try again.');
        } finally {
            downloadBtn.disabled = false;
            downloadBtn.querySelector('span').textContent = 'Download';
        }
    });

    // ================================================
    // INIT
    // ================================================
    renderHistory();

})();
