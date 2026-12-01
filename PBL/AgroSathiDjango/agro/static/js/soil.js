// KisanMitra Soil Health Analysis Client JS

document.addEventListener('DOMContentLoaded', () => {
  const soilForm = document.getElementById('soilForm');
  const resultsDiv = document.getElementById('soilResults');
  const placeholder = document.getElementById('soilPlaceholder');

  // Input elements
  const nInput = document.getElementById('n');
  const pInput = document.getElementById('p');
  const kInput = document.getElementById('k');
  const phInput = document.getElementById('ph');
  const soilTypeSelect = document.getElementById('soilType');
  const cropTypeSelect = document.getElementById('cropType');
  const areaInput = document.getElementById('area');

  // DOM Elements to update in result
  const healthGaugeVal = document.getElementById('healthGaugeVal');
  const healthClassLbl = document.getElementById('healthClassLbl');
  const nBar = document.getElementById('nProgressBar');
  const nVal = document.getElementById('nValue');
  const pBar = document.getElementById('pProgressBar');
  const pVal = document.getElementById('pValue');
  const kBar = document.getElementById('kProgressBar');
  const kVal = document.getElementById('kValue');
  const phVal = document.getElementById('phValue');
  const phBar = document.getElementById('phProgressBar');
  const suggestionsList = document.getElementById('soilSuggestionsList');

  const getCsrfToken = () => {
    return (document.querySelector('[name=csrfmiddlewaretoken]') ? document.querySelector('[name=csrfmiddlewaretoken]').value : '');
  };

  if (soilForm) {
    soilForm.addEventListener('submit', (e) => {
      e.preventDefault();

      const N = parseFloat(nInput.value) || 0;
      const P = parseFloat(pInput.value) || 0;
      const K = parseFloat(kInput.value) || 0;
      const ph = parseFloat(phInput.value) || 7.0;
      const soil_type = soilTypeSelect.value;
      const crop_type = cropTypeSelect.value;
      const area_ha = parseFloat(areaInput.value) || 1.0;

      const payload = {
        N, P, K, ph, soil_type, crop_type, area_ha,
        units: 'ppm'
      };

      fetch('/api/soil-analysis/', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'X-CSRFToken': getCsrfToken()
        },
        body: JSON.stringify(payload)
      })
        .then(res => {
          if (res.ok) return res.json();
          throw new Error('Soil analysis failed');
        })
        .then(data => {
          if (placeholder) placeholder.classList.add('d-none');
          if (resultsDiv) resultsDiv.classList.remove('d-none');

          // Render Score & Class
          let score = 85;
          let colorClass = 'text-success';
          let borderClass = '#15803d';

          if (data.predicted_class === 'Low Fertility') {
            score = 35;
            colorClass = 'text-danger';
            borderClass = '#ef4444';
          } else if (data.predicted_class === 'Medium Fertility') {
            score = 65;
            colorClass = 'text-warning';
            borderClass = '#eab308';
          }

          if (healthGaugeVal) {
            healthGaugeVal.textContent = score;
            healthGaugeVal.parentElement.style.borderColor = borderClass;
          }
          if (healthClassLbl) {
            healthClassLbl.textContent = data.predicted_class || 'Medium Fertility';
            healthClassLbl.className = `fw-bold fs-4 ${colorClass}`;
          }

          // Optimal vs current percentages
          const opt = data.optimal || { N: 50, P: 30, K: 80 };
          const nPct = Math.min(100, (N / opt.N) * 100).toFixed(0);
          const pPct = Math.min(100, (P / opt.P) * 100).toFixed(0);
          const kPct = Math.min(100, (K / opt.K) * 100).toFixed(0);

          if (nBar) nBar.style.width = `${nPct}%`;
          if (nVal) nVal.textContent = `${N} / ${opt.N} ppm (${nPct}%)`;
          if (pBar) pBar.style.width = `${pPct}%`;
          if (pVal) pVal.textContent = `${P} / ${opt.P} ppm (${pPct}%)`;
          if (kBar) kBar.style.width = `${kPct}%`;
          if (kVal) kVal.textContent = `${K} / ${opt.K} ppm (${kPct}%)`;

          // pH bar math (typical pH 0 to 14)
          const phPct = Math.min(100, (ph / 14) * 100).toFixed(0);
          if (phBar) phBar.style.width = `${phPct}%`;
          if (phVal) phVal.textContent = `${ph} / 14 (${ph >= 6.0 && ph <= 7.5 ? 'Good' : 'Skewed'})`;

          // Render Suggestions List
          if (suggestionsList) {
            suggestionsList.innerHTML = '';
            const sug = data.suggestions || [];
            
            if (sug.length === 0) {
              suggestionsList.innerHTML = `
                <div class="alert alert-success d-flex align-items-center gap-2 mb-0">
                  <i class="fas fa-check-circle fs-5"></i>
                  <div><strong>Perfect Soil Balance!</strong> Your soil has adequate nutrients for this crop cycle. No fertilizer amendments are required.</div>
                </div>
              `;
              return;
            }

            sug.forEach(s => {
              const div = document.createElement('div');
              div.className = 'border-start border-4 border-success ps-3 py-2 mb-3 bg-light rounded';
              div.innerHTML = `
                <h6 class="fw-bold mb-1 text-success">${s.nutrient} Deficit: ${s.suggest_apply_kg_per_ha} kg/ha</h6>
                <p class="text-secondary small mb-0">Recommended total for your area: <strong>${s.suggest_apply_total_kg_for_area} kg</strong>. Note: ${s.note || 'Apply appropriate NPK'}.</p>
              `;
              suggestionsList.appendChild(div);
            });
          }
        })
        .catch(err => {
          alert('Error performing soil analysis calculation: ' + err.message);
        });
    });
  }
});