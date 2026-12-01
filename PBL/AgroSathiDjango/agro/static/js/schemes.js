// KisanMitra Government Schemes Client JS

document.addEventListener('DOMContentLoaded', () => {
  const schemesList = document.getElementById('schemesList');
  const btnFilter = document.getElementById('btnFilter');
  const filterState = document.getElementById('filterState');
  const filterCategory = document.getElementById('filterCategory');
  const filterQ = document.getElementById('filterQ');

  const getCsrfToken = () => {
    return (document.querySelector('[name=csrfmiddlewaretoken]') ? document.querySelector('[name=csrfmiddlewaretoken]').value : '');
  };

  // Helper to fetch and display schemes
  const fetchSchemes = () => {
    if (schemesList) {
      schemesList.innerHTML = `
        <div class="text-center py-4">
          <span class="spinner-border text-success" role="status"></span>
          <p class="text-muted small mt-2">Fetching government schemes catalog...</p>
        </div>
      `;
    }

    const state = filterState ? filterState.value.trim() : '';
    const category = filterCategory ? filterCategory.value : '';
    const q = filterQ ? filterQ.value.trim() : '';

    const urlParams = new URLSearchParams({ state, category, q }).toString();

    fetch(`/api/schemes/?${urlParams}`)
      .then(res => res.json())
      .then(data => {
        renderSchemes(data.schemes || []);
      })
      .catch(err => {
        if (schemesList) {
          schemesList.innerHTML = `<div class="alert alert-danger">Error loading schemes: ${err.message}</div>`;
        }
      });
  };

  // Render schemes elements
  const renderSchemes = (items) => {
    if (!schemesList) return;
    schemesList.innerHTML = '';

    if (items.length === 0) {
      schemesList.innerHTML = `
        <div class="text-center py-5 text-muted">
          <i class="fas fa-landmark fa-3x opacity-50 mb-3"></i>
          <h5>No schemes found matching your search.</h5>
          <p class="small">Try changing your state or category selectors.</p>
        </div>
      `;
      return;
    }

    items.forEach((item, index) => {
      const card = document.createElement('div');
      card.className = 'card glass-card p-4 mb-3 text-start';
      
      const statesText = item.states ? item.states.join(', ') : 'All India';
      const cleanCategory = item.category ? item.category.replace('_', ' ').toUpperCase() : 'GENERAL';

      // Application steps formatting
      let stepsHTML = '';
      if (item.application_steps && item.application_steps.length > 0) {
        stepsHTML = '<ol class="ps-3 mb-0">';
        item.application_steps.forEach(step => {
          stepsHTML += `<li class="small text-secondary mb-1">${step}</li>`;
        });
        stepsHTML += '</ol>';
      } else {
        stepsHTML = '<p class="small text-muted mb-0">Refer to official website for application guides.</p>';
      }

      card.innerHTML = `
        <div class="d-flex justify-content-between align-items-start mb-2">
          <div>
            <span class="badge bg-success-subtle text-success border border-success-subtle px-2.5 py-1 rounded-pill small mb-2 d-inline-block">${cleanCategory}</span>
            <h4 class="fw-bold text-dark mb-1">${item.title}</h4>
            <span class="text-muted small"><i class="fas fa-map-marker-alt text-danger me-1"></i>Applicable States: <strong>${statesText}</strong></span>
          </div>
          <button type="button" class="btn btn-light rounded-circle shadow-none border fav-btn" data-id="${item.id}" title="Bookmark Scheme">
            <i class="far fa-heart text-danger"></i>
          </button>
        </div>

        <p class="text-secondary small mb-3">${item.short || item.description || ''}</p>

        <!-- Collapsible Details section -->
        <div class="collapse" id="detailsCollapse${index}">
          <div class="pt-3 border-top mt-2">
            <div class="row g-3">
              <div class="col-md-6">
                <h6 class="fw-bold text-success mb-1">Eligibility Criteria:</h6>
                <p class="small text-secondary">${item.eligibility || 'All farming communities eligible.'}</p>
              </div>
              <div class="col-md-6">
                <h6 class="fw-bold text-success mb-1">Scheme Benefits:</h6>
                <p class="small text-secondary">${item.benefits || 'Financial/Subsidized supports.'}</p>
              </div>
              <div class="col-12">
                <h6 class="fw-bold text-success mb-2">Application Procedure:</h6>
                ${stepsHTML}
              </div>
            </div>
          </div>
        </div>

        <div class="d-flex gap-2 justify-content-end align-items-center mt-3 border-top pt-3">
          <button type="button" class="btn btn-outline-success btn-sm rounded-pill px-3" data-bs-toggle="collapse" data-bs-target="#detailsCollapse${index}">
            <i class="fas fa-eye me-1"></i> View Requirements
          </button>
          
          <a href="${item.apply_url || 'https://www.myscheme.gov.in/'}" target="_blank" class="btn btn-success btn-sm rounded-pill px-4 fw-bold" style="background-color: var(--primary); border: none;">
            <i class="fas fa-external-link-alt me-1"></i> Apply Online
          </a>
        </div>
      `;

      // Favorite toggle trigger
      const favBtn = card.querySelector('.fav-btn');
      favBtn.addEventListener('click', () => {
        const id = favBtn.getAttribute('data-id');
        toggleFavorite(id, favBtn);
      });

      schemesList.appendChild(card);
    });
  };

  const toggleFavorite = (schemeId, btnElement) => {
    fetch('/api/schemes/favorite/', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'X-CSRFToken': getCsrfToken()
      },
      body: JSON.stringify({ scheme_id: schemeId })
    })
      .then(res => res.json())
      .then(data => {
        const icon = btnElement.querySelector('i');
        if (data.is_favorite) {
          icon.className = 'fas fa-heart text-danger';
        } else {
          icon.className = 'far fa-heart text-danger';
        }
      })
      .catch(e => console.log('Scheme bookmark error:', e));
  };

  // Event listeners
  if (btnFilter) {
    btnFilter.addEventListener('click', fetchSchemes);
  }

  // Initial fetch
  fetchSchemes();
});