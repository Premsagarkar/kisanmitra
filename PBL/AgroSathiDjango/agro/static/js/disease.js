// KisanMitra Crop Disease Detection Client JS

document.addEventListener('DOMContentLoaded', () => {
  const dropZone = document.getElementById('dropZone');
  const fileInput = document.getElementById('fileInput');
  const previewWrap = document.getElementById('previewWrap');
  const thumb = document.getElementById('thumb');
  const analyzeBtn = document.getElementById('analyzeBtn');
  const resetBtn = document.getElementById('resetBtn');
  const statusDiv = document.getElementById('status');
  const resultsDiv = document.getElementById('results');
  const placeholder = document.getElementById('resultPlaceholder');

  let selectedFile = null;

  // Prevent drag defaults
  ['dragenter', 'dragover', 'dragleave', 'drop'].forEach(eventName => {
    dropZone.addEventListener(eventName, preventDefaults, false);
    document.body.addEventListener(eventName, preventDefaults, false);
  });

  function preventDefaults(e) {
    e.preventDefault();
    e.stopPropagation();
  }

  // Highlights drop area
  ['dragenter', 'dragover'].forEach(eventName => {
    dropZone.addEventListener(eventName, () => dropZone.classList.add('dragover'), false);
  });

  ['dragleave', 'drop'].forEach(eventName => {
    dropZone.addEventListener(eventName, () => dropZone.classList.remove('dragover'), false);
  });

  // Handle dropped files
  dropZone.addEventListener('drop', (e) => {
    const dt = e.dataTransfer;
    const files = dt.files;
    if (files.length > 0) {
      handleFile(files[0]);
    }
  });

  // Handle selected files
  fileInput.addEventListener('change', () => {
    if (fileInput.files.length > 0) {
      handleFile(fileInput.files[0]);
    }
  });

  // Click on dropzone triggers input
  dropZone.addEventListener('click', () => {
    fileInput.click();
  });

  // File preview & button activation
  function handleFile(file) {
    if (!file.type.startsWith('image/')) {
      alert('Please upload a valid image file (PNG/JPG).');
      return;
    }
    selectedFile = file;
    
    const reader = new FileReader();
    reader.onload = (e) => {
      thumb.src = e.target.result;
      previewWrap.classList.remove('d-none');
      dropZone.classList.add('d-none');
      analyzeBtn.disabled = false;
      statusDiv.textContent = 'Leaf photo selected ready for diagnosis.';
    };
    reader.readAsDataURL(file);
  }

  // Reset function
  const resetUpload = () => {
    selectedFile = null;
    fileInput.value = '';
    previewWrap.classList.add('d-none');
    dropZone.classList.remove('d-none');
    analyzeBtn.disabled = true;
    statusDiv.textContent = '';
    resultsDiv.classList.add('d-none');
    resultsDiv.innerHTML = '';
    if (placeholder) placeholder.classList.remove('d-none');
  };

  resetBtn.addEventListener('click', resetUpload);

  // Trigger analysis POST request
  analyzeBtn.addEventListener('click', () => {
    if (!selectedFile) return;

    statusDiv.textContent = 'Analyzing leaf patterns...';
    analyzeBtn.disabled = true;

    const fd = new FormData();
    fd.append('image', selectedFile);
    
    // Get csrf token
    const csrf = (document.querySelector('[name=csrfmiddlewaretoken]') ? document.querySelector('[name=csrfmiddlewaretoken]').value : '');
    
    fetch('/api/detect-disease/', {
      method: 'POST',
      headers: {
        'X-CSRFToken': csrf
      },
      body: fd
    })
      .then(res => {
        if (res.ok) return res.json();
        return res.json().then(errData => {
          throw new Error(errData.error || 'Diagnostic server error');
        });
      })
      .then(data => {
        statusDiv.textContent = '';
        analyzeBtn.disabled = false;
        
        if (placeholder) placeholder.classList.add('d-none');
        resultsDiv.classList.remove('d-none');

        // Formulate output components
        const confidenceVal = data.confidence || 0;
        // Check if confidence is decimal (0-1) or percentage (0-100)
        const confidencePercent = confidenceVal <= 1 ? (confidenceVal * 100).toFixed(0) : confidenceVal.toFixed(0);
        
        let diseaseName = 'Healthy Leaf / Undetected';
        let severity = 'Low';
        let severityBadgeClass = 'bg-success';
        if (data.predictions && data.predictions.length > 0) {
          diseaseName = data.predictions[0].disease;
          // Determine mock severity levels
          if (confidencePercent > 80) {
            severity = 'High';
            severityBadgeClass = 'bg-danger';
          } else if (confidencePercent > 50) {
            severity = 'Medium';
            severityBadgeClass = 'bg-warning text-dark';
          }
        }

        // Render treatment steps
        let treatmentHTML = '';
        if (data.top_solution && data.top_solution.length > 0) {
          data.top_solution.forEach((step, index) => {
            treatmentHTML += `<li>${index + 1}. ${step}</li>`;
          });
        } else {
          treatmentHTML = '<li>No treatments specified. Consult a local expert if condition worsens.</li>';
        }

        resultsDiv.innerHTML = `
          <div class="card glass-card border-0 p-4">
            <div class="d-flex justify-content-between align-items-center mb-3">
              <h5 class="fw-bold mb-0 text-success"><i class="fas fa-file-invoice me-2"></i>Diagnostic Result</h5>
              <span class="badge ${severityBadgeClass} px-3 py-1 rounded-pill small">${severity} Severity</span>
            </div>

            <div class="mb-4">
              <h3 class="fw-bold text-dark mb-1">${diseaseName}</h3>
              <p class="text-muted small">Analysis Source: ${data.source || 'Local CV engine'}</p>
            </div>

            <!-- Confidence progress meter -->
            <div class="mb-4">
              <div class="d-flex justify-content-between align-items-center mb-1">
                <span class="small fw-semibold text-secondary">Confidence Level</span>
                <span class="small fw-bold text-success">${confidencePercent}%</span>
              </div>
              <div class="progress" style="height: 10px; border-radius: var(--radius-pill);">
                <div class="progress-bar bg-success" role="progressbar" style="width: ${confidencePercent}%;" aria-valuenow="${confidencePercent}" aria-valuemin="0" aria-valuemax="100"></div>
              </div>
            </div>

            <!-- Treatment Advisories -->
            <div class="mb-4">
              <h6 class="fw-bold mb-2">Recommended Treatments:</h6>
              <ul class="text-secondary ps-3 small d-flex flex-column gap-1">
                ${treatmentHTML}
              </ul>
            </div>

            <div class="d-flex gap-2">
              <button type="button" class="btn btn-success flex-grow-1 rounded-pill fw-bold" onclick="window.print()" style="background-color: var(--primary); border: none;">
                <i class="fas fa-download me-1"></i> Download Report
              </button>
              <button type="button" class="btn btn-outline-secondary rounded-pill px-4" id="uploadAnotherBtn">
                Upload Another
              </button>
            </div>
          </div>
        `;

        document.getElementById('uploadAnotherBtn').addEventListener('click', resetUpload);
      })
      .catch(err => {
        statusDiv.textContent = '';
        analyzeBtn.disabled = false;
        alert('Diagnostic Failed: ' + err.message);
      });
  });
});