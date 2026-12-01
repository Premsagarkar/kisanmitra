// KisanMitra Smart Crop Advisory Client JS

document.addEventListener('DOMContentLoaded', () => {
  const cropForm = document.getElementById('crop-form');
  const resultDiv = document.getElementById('result');
  const statusSpan = document.getElementById('status');

  const getCsrfToken = () => {
    return (document.querySelector('[name=csrfmiddlewaretoken]') ? document.querySelector('[name=csrfmiddlewaretoken]').value : '');
  };

  if (cropForm) {
    cropForm.addEventListener('submit', (e) => {
      e.preventDefault();

      if (statusSpan) statusSpan.textContent = 'Analyzing parameters...';

      const soil = document.getElementById('soil').value;
      const season = document.getElementById('season').value;
      const temp = parseFloat(document.getElementById('temp').value) || 25;
      const ph = parseFloat(document.getElementById('ph').value) || 7.0;
      const rainfall = parseFloat(document.getElementById('rainfall').value) || 500;

      const payload = { soil, season, temp, ph, rainfall };

      fetch('/api/crop-advisory/', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'X-CSRFToken': getCsrfToken()
        },
        body: JSON.stringify(payload)
      })
        .then(res => {
          if (res.ok) return res.json();
          throw new Error('Recommendation request failed');
        })
        .then(data => {
          if (statusSpan) statusSpan.textContent = '';
          if (resultDiv) {
            resultDiv.classList.remove('d-none');
            
            // Build crops list HTML
            let cropsHTML = '';
            const predictions = data.predictions || [];
            
            if (predictions.length === 0) {
              cropsHTML = '<p class="text-muted small py-3">No matching crop recommendations found for your selection.</p>';
            } else {
              predictions.forEach(p => {
                const probPercent = (p.probability * 100).toFixed(0);
                let progressColor = 'bg-success';
                if (probPercent < 50) progressColor = 'bg-warning';
                
                cropsHTML += `
                  <div class="border-bottom py-3 text-start">
                    <div class="d-flex justify-content-between align-items-center mb-1">
                      <span class="fw-bold text-dark fs-5">${p.crop}</span>
                      <span class="badge bg-success-subtle text-success border border-success-subtle px-3 py-1 rounded-pill small fw-bold">${probPercent}% Match</span>
                    </div>
                    <div class="progress mb-2" style="height: 8px; border-radius: var(--radius-pill);">
                      <div class="progress-bar ${progressColor}" role="progressbar" style="width: ${probPercent}%" aria-valuenow="${probPercent}" aria-valuemin="0" aria-valuemax="100"></div>
                    </div>
                    <p class="text-secondary small mb-0">Highly compatible with ${soil} soil type and ${season} temperature variables.</p>
                  </div>
                `;
              });
            }

            resultDiv.innerHTML = `
              <div class="result-panel mt-4 p-4 rounded-4" style="background: var(--bg-secondary); border-left: 5px solid var(--primary); border-radius: var(--radius-md) !important; border-top: 1px solid var(--border-color); border-right: 1px solid var(--border-color); border-bottom: 1px solid var(--border-color);">
                <h5 class="fw-bold mb-3 text-success"><i class="fas fa-square-poll-vertical me-2"></i>Recommended Crops</h5>
                <div class="d-flex flex-column gap-2 mb-4">
                  ${cropsHTML}
                </div>
                <div class="alert alert-success d-flex align-items-center gap-2 mb-0 py-2 small" style="border-radius: var(--radius-md);">
                  <i class="fas fa-info-circle"></i>
                  <span>${data.note || 'Calculated using historical meteorological records.'}</span>
                </div>
              </div>
            `;
          }
        })
        .catch(err => {
          if (statusSpan) statusSpan.textContent = '';
          alert('Error generating crop recommendations: ' + err.message);
        });
    });
  }
});