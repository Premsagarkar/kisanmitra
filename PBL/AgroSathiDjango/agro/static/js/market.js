// KisanMitra APMC Mandi Prices Dashboard Client JS

document.addEventListener('DOMContentLoaded', () => {
  const queryForm = document.getElementById('mandiQueryForm');
  const cropInput = document.getElementById('cropSearch');
  const stateSelect = document.getElementById('stateSelect');
  const districtInput = document.getElementById('districtInput');
  const mandiResultsTable = document.getElementById('mandiResultsTable');
  const watchlistChips = document.getElementById('watchlistChips');
  const addWatchlistBtn = document.getElementById('addWatchlistBtn');
  const exportBtn = document.getElementById('exportBtn');
  const loadingIndicator = document.getElementById('mandiLoading');
  const errorAlert = document.getElementById('mandiError');

  let currentCrop = 'Tomato';
  let currentState = 'Karnataka';
  let currentDistrict = '';

  const getCsrfToken = () => {
    return (document.querySelector('[name=csrfmiddlewaretoken]') ? document.querySelector('[name=csrfmiddlewaretoken]').value : '');
  };

  // Helper to fetch and display Mandi records
  const fetchPrices = (params) => {
    if (loadingIndicator) loadingIndicator.classList.remove('d-none');
    if (errorAlert) errorAlert.classList.add('d-none');
    
    // Convert to query string
    const urlParams = new URLSearchParams(params).toString();

    fetch(`/api/market-prices/?${urlParams}`)
      .then(res => {
        if (res.ok) return res.json();
        throw new Error('Failed to load Mandi prices');
      })
      .then(data => {
        if (loadingIndicator) loadingIndicator.classList.add('d-none');
        
        // Save current search inputs for context
        currentCrop = params.crop || 'Tomato';
        currentState = params.state || '';
        currentDistrict = params.district || '';

        // Update Watchlist chips in UI
        if (data.watchlist) {
          renderWatchlist(data.watchlist);
        }

        // Render records in table
        if (mandiResultsTable) {
          mandiResultsTable.innerHTML = '';
          const records = data.records || [];
          
          if (records.length === 0) {
            mandiResultsTable.innerHTML = `
              <tr>
                <td colspan="6" class="text-center py-4 text-muted">No Mandi price records found matching your filters. Try selecting a different crop or state.</td>
              </tr>
            `;
            return;
          }

          records.forEach(r => {
            const tr = document.createElement('tr');
            // Determine visual price fluctuations trend
            const trend = (r.price_diff || 0) >= 0 ? 'up' : 'down';
            const priceVal = r.modal_price || r.modal_value || '--';
            const changePercent = r.price_diff_percent ? `${r.price_diff_percent > 0 ? '+' : ''}${r.price_diff_percent}%` : '--';
            const trendBadgeClass = trend === 'up' ? 'bg-success-subtle text-success border-success-subtle' : 'bg-danger-subtle text-danger border-danger-subtle';

            tr.innerHTML = `
              <td><span class="fw-bold">${r.crop || r.commodity || '--'}</span></td>
              <td>${r.market || '--'}</td>
              <td>${r.district || '--'}</td>
              <td>${r.state || '--'}</td>
              <td class="fw-bold text-dark">₹${priceVal}</td>
              <td>
                <span class="badge ${trendBadgeClass} border px-2 py-1 rounded-pill small">
                  <i class="fas fa-caret-${trend === 'up' ? 'up' : 'down'} me-1"></i>${changePercent}
                </span>
              </td>
            `;
            mandiResultsTable.appendChild(tr);
          });
        }
      })
      .catch(err => {
        if (loadingIndicator) loadingIndicator.classList.add('d-none');
        if (errorAlert) {
          errorAlert.textContent = err.message || 'Mandi price api offline.';
          errorAlert.classList.remove('d-none');
        }
      });
  };

  // Render Watchlist favorites tags
  const renderWatchlist = (items) => {
    if (!watchlistChips) return;
    watchlistChips.innerHTML = '';
    
    if (items.length === 0) {
      watchlistChips.innerHTML = '<span class="text-muted small">No favorite crops added.</span>';
      return;
    }

    items.forEach(w => {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'btn btn-sm btn-outline-success me-2 mb-2 d-inline-flex align-items-center gap-1';
      btn.style.borderRadius = 'var(--radius-pill)';
      btn.innerHTML = `
        <span>${w.crop}${w.state ? ` (${w.state})` : ''}</span>
        <i class="fas fa-times text-danger remove-fav-icon" style="cursor: pointer; padding: 2px;"></i>
      `;
      
      // Chip click: load this crop weather
      btn.querySelector('span').addEventListener('click', () => {
        fetchPrices({ crop: w.crop, state: w.state });
      });

      // Cross click: remove from favorites
      btn.querySelector('.remove-fav-icon').addEventListener('click', (e) => {
        e.stopPropagation();
        toggleWatchlist('remove', w.crop, w.state);
      });

      watchlistChips.appendChild(btn);
    });
  };

  // Manage Favorites API calls
  const toggleWatchlist = (action, crop, state) => {
    fetch('/api/market-watchlist/', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'X-CSRFToken': getCsrfToken()
      },
      body: JSON.stringify({ action, crop, state })
    })
      .then(res => res.json())
      .then(data => {
        if (data.watchlist) {
          renderWatchlist(data.watchlist);
        }
      })
      .catch(e => console.log('Watchlist error:', e));
  };

  // Trigger search on form submit
  if (queryForm) {
    queryForm.addEventListener('submit', (e) => {
      e.preventDefault();
      const crop = cropInput.value.trim();
      const state = stateSelect.value;
      const district = districtInput.value.trim();
      
      fetchPrices({ crop, state, district });
    });
  }

  // Add current search to favorites
  if (addWatchlistBtn) {
    addWatchlistBtn.addEventListener('click', () => {
      toggleWatchlist('add', currentCrop, currentState);
    });
  }

  // Export CSV Prices
  if (exportBtn) {
    exportBtn.addEventListener('click', () => {
      const url = `/api/market-prices/export/?crop=${currentCrop}&state=${currentState}&district=${currentDistrict}`;
      window.open(url, '_blank');
    });
  }

  // Initial pricing load on mount
  const container = document.querySelector('[data-default-state]');
  const defaultState = container ? container.getAttribute('data-default-state') : 'Karnataka';
  const defaultCrop = container ? container.getAttribute('data-default-crop') : 'Tomato';
  const defaultDistrict = container ? container.getAttribute('data-default-district') : '';

  fetchPrices({ crop: defaultCrop, state: defaultState, district: defaultDistrict });
});