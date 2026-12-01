// KisanMitra Yield & Profit Forecast Client JS

document.addEventListener('DOMContentLoaded', () => {
  const predictForm = document.getElementById('predictionForm');
  const resultsDiv = document.getElementById('predictionResults');
  const placeholder = document.getElementById('predictionPlaceholder');
  const chartCanvas = document.getElementById('yieldCostChart');

  // Input fields
  const cropInput = document.getElementById('crop_type');
  const farmSizeInput = document.getElementById('farm_size');
  const soilTypeSelect = document.getElementById('soil_type');
  const seasonSelect = document.getElementById('season');
  const rainfallInput = document.getElementById('rainfall');
  const tempInput = document.getElementById('temperature');
  const seedInput = document.getElementById('seed_cost');
  const fertInput = document.getElementById('fertilizer_cost');
  const laborInput = document.getElementById('labor_cost');
  const fetchWeatherBtn = document.getElementById('fetchWeatherBtn');

  // Result fields to update
  const resYield = document.getElementById('resYield');
  const resRevenue = document.getElementById('resRevenue');
  const resExpenses = document.getElementById('resExpenses');
  const resProfit = document.getElementById('resProfit');
  const resMargin = document.getElementById('resMargin');
  const resRecommendations = document.getElementById('resRecommendations');

  const getCsrfToken = () => {
    return (document.querySelector('[name=csrfmiddlewaretoken]') ? document.querySelector('[name=csrfmiddlewaretoken]').value : '');
  };

  // Fetch current weather to set temp/rainfall values dynamically
  if (fetchWeatherBtn) {
    fetchWeatherBtn.addEventListener('click', () => {
      fetchWeatherBtn.innerHTML = '<i class="fas fa-spinner fa-spin"></i>';
      fetch('/api/public/preview/')
        .then(res => res.json())
        .then(data => {
          fetchWeatherBtn.innerHTML = '<i class="fas fa-sync-alt"></i>';
          if (data && data.weather && !data.weather.error) {
            const w = data.weather;
            if (tempInput) tempInput.value = w.current.temp || 25;
            if (rainfallInput) rainfallInput.value = w.current.humidity ? (w.current.humidity * 8).toFixed(0) : 500;
          }
        })
        .catch(() => {
          fetchWeatherBtn.innerHTML = '<i class="fas fa-sync-alt"></i>';
          alert('Could not sync current location values. Using defaults.');
        });
    });
  }

  // Handle calculation submission
  if (predictForm) {
    predictForm.addEventListener('submit', (e) => {
      e.preventDefault();

      const payload = {
        crop_type: cropInput.value,
        farm_size: parseFloat(farmSizeInput.value) || 1.0,
        soil_type: soilTypeSelect.value,
        season: seasonSelect.value,
        rainfall: parseFloat(rainfallInput.value) || 500,
        temperature: parseFloat(tempInput.value) || 25,
        seed_cost: parseFloat(seedInput.value) || 0,
        fertilizer_cost: parseFloat(fertInput.value) || 0,
        labor_cost: parseFloat(laborInput.value) || 0
      };

      fetch('/api/yield-prediction/', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'X-CSRFToken': getCsrfToken()
        },
        body: JSON.stringify(payload)
      })
        .then(res => {
          if (res.ok) return res.json();
          throw new Error('Calculation query failed');
        })
        .then(data => {
          if (placeholder) placeholder.classList.add('d-none');
          if (resultsDiv) resultsDiv.classList.remove('d-none');

          // Update metrics
          if (resYield) resYield.textContent = `${data.expected_yield ? data.expected_yield.toFixed(1) : '--'} Qtl`;
          if (resRevenue) resRevenue.textContent = `₹${data.estimated_revenue ? data.estimated_revenue.toLocaleString() : '--'}`;
          if (resExpenses) resExpenses.textContent = `₹${data.estimated_expenses ? data.estimated_expenses.toLocaleString() : '--'}`;
          
          if (resProfit) {
            const profit = data.estimated_profit || 0;
            resProfit.textContent = `₹${profit.toLocaleString()}`;
            resProfit.className = `fw-bold text-${profit >= 0 ? 'success' : 'danger'}`;
          }

          if (resMargin) {
            const margin = data.profit_margin || 0;
            resMargin.textContent = `${margin.toFixed(0)}%`;
            resMargin.className = `badge bg-${margin >= 0 ? 'success' : 'danger'}-subtle text-${margin >= 0 ? 'success' : 'danger'} border rounded-pill px-3 py-1 font-semibold`;
          }

          // Ingest recommendations list
          if (resRecommendations) {
            resRecommendations.innerHTML = '';
            const recs = data.recommendations || [];
            
            if (recs.length === 0) {
              resRecommendations.innerHTML = '<div class="text-muted small">No specific crop care warnings generated. Grow as scheduled.</div>';
            } else {
              recs.forEach(r => {
                const div = document.createElement('div');
                div.className = 'border-start border-4 border-success ps-3 py-1.5 mb-2 bg-light rounded';
                div.innerHTML = `<span class="small text-secondary fw-semibold">${r}</span>`;
                resRecommendations.appendChild(div);
              });
            }
          }

          // Draw Canvas Expense vs Profit breakdown
          if (chartCanvas) {
            const ctx = chartCanvas.getContext('2d');
            const width = chartCanvas.clientWidth;
            const height = chartCanvas.clientHeight;
            chartCanvas.width = width;
            chartCanvas.height = height;

            ctx.clearRect(0, 0, width, height);

            // Draw a simple bar visual chart
            const seed = payload.seed_cost;
            const fert = payload.fertilizer_cost;
            const labor = payload.labor_cost;
            const profit = Math.max(0, data.estimated_profit || 0);
            
            const total = seed + fert + labor + profit || 1;
            const barW = width - 40;
            
            // Draw stacked colored bar
            const xSeed = 20;
            const wSeed = (seed / total) * barW;
            const wFert = (fert / total) * barW;
            const wLabor = (labor / total) * barW;
            const wProfit = (profit / total) * barW;

            // Seed: red/orange
            ctx.fillStyle = '#ef4444';
            ctx.fillRect(xSeed, 20, wSeed, 30);

            // Fert: yellow/amber
            ctx.fillStyle = '#f59e0b';
            ctx.fillRect(xSeed + wSeed, 20, wFert, 30);

            // Labor: blue
            ctx.fillStyle = '#3b82f6';
            ctx.fillRect(xSeed + wSeed + wFert, 20, wLabor, 30);

            // Profit: green
            ctx.fillStyle = '#10b981';
            ctx.fillRect(xSeed + wSeed + wFert + wLabor, 20, wProfit, 30);

            // Legend labels
            ctx.font = '10px Plus Jakarta Sans';
            ctx.fillStyle = '#64748b';
            ctx.fillText('Seed', 20, 75);
            ctx.fillStyle = '#ef4444';
            ctx.fillRect(50, 68, 8, 8);

            ctx.fillStyle = '#64748b';
            ctx.fillText('Fertilizer', 75, 75);
            ctx.fillStyle = '#f59e0b';
            ctx.fillRect(125, 68, 8, 8);

            ctx.fillStyle = '#64748b';
            ctx.fillText('Labor', 150, 75);
            ctx.fillStyle = '#3b82f6';
            ctx.fillRect(180, 68, 8, 8);

            ctx.fillStyle = '#64748b';
            ctx.fillText('Profit', 205, 75);
            ctx.fillStyle = '#10b981';
            ctx.fillRect(235, 68, 8, 8);
          }
        })
        .catch(err => {
          alert('Error performing yield prediction calculation: ' + err.message);
        });
    });
  }
});