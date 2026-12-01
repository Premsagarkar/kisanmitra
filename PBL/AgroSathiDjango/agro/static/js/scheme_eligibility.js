// KisanMitra Scheme Eligibility Checker Client JS

document.addEventListener('DOMContentLoaded', () => {
  const checkForm = document.getElementById('eligibilityForm');
  const resultsDiv = document.getElementById('eligibilityResults');
  const placeholder = document.getElementById('eligibilityPlaceholder');

  const getCsrfToken = () => {
    return (document.querySelector('[name=csrfmiddlewaretoken]') ? document.querySelector('[name=csrfmiddlewaretoken]').value : '');
  };

  if (checkForm) {
    checkForm.addEventListener('submit', (e) => {
      e.preventDefault();

      if (placeholder) {
        placeholder.innerHTML = `
          <div class="text-center py-5">
            <span class="spinner-border text-success" role="status"></span>
            <p class="text-muted small mt-2">Evaluating scheme eligibility match profiles...</p>
          </div>
        `;
      }

      const state = document.getElementById('state').value;
      const category = document.getElementById('category').value;
      const land_holding_size = parseFloat(document.getElementById('land_holding').value) || 0.0;
      const crop_type = document.getElementById('crop_type').value;
      const irrigation_availability = document.getElementById('irrigation').value;

      const payload = {
        state,
        category,
        land_holding_size,
        crop_type,
        irrigation_availability
      };

      fetch('/api/schemes/eligibility/', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'X-CSRFToken': getCsrfToken()
        },
        body: JSON.stringify(payload)
      })
        .then(res => {
          if (res.ok) return res.json();
          throw new Error('Eligibility validation failed');
        })
        .then(data => {
          if (placeholder) placeholder.classList.add('d-none');
          if (resultsDiv) {
            resultsDiv.classList.remove('d-none');
            resultsDiv.innerHTML = '';
            
            const schemes = data.schemes || [];
            
            if (schemes.length === 0) {
              resultsDiv.innerHTML = `
                <div class="text-center py-5 text-muted">
                  <i class="fas fa-circle-xmark fa-3x text-danger mb-3"></i>
                  <h5>No eligible schemes matched.</h5>
                  <p class="small">Try adjusting land size or selecting a different crop category.</p>
                </div>
              `;
              return;
            }

            schemes.forEach((item, index) => {
              const score = Math.max(0, Math.min(100, item.score || 80));
              let badgeClass = 'bg-success';
              let badgeText = 'Excellent Match';
              
              if (score < 60) {
                badgeClass = 'bg-danger';
                badgeText = 'Low Match';
              } else if (score < 80) {
                badgeClass = 'bg-warning text-dark';
                badgeText = 'Good Match';
              }

              const card = document.createElement('div');
              card.className = 'card glass-card p-4 mb-3 text-start';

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
                    <span class="badge ${badgeClass} px-3 py-1 rounded-pill small mb-2 d-inline-block fw-bold">${badgeText} (${score}%)</span>
                    <h5 class="fw-bold text-dark mb-1">${item.title}</h5>
                    <span class="text-muted small">Category: <strong>${item.category ? item.category.replace('_', ' ').toUpperCase() : 'GENERAL'}</strong></span>
                  </div>
                  <button type="button" class="btn btn-light rounded-circle shadow-none border fav-btn" data-id="${item.scheme_id}" title="Bookmark Scheme">
                    <i class="${item.is_favorite ? 'fas' : 'far'} fa-heart text-danger"></i>
                  </button>
                </div>

                <p class="text-secondary small mb-3">${item.short || item.description || ''}</p>

                <div class="collapse" id="eligCollapse${index}">
                  <div class="pt-3 border-top mt-2">
                    <div class="row g-3">
                      <div class="col-md-6">
                        <h6 class="fw-bold text-success mb-1">Eligibility Criteria:</h6>
                        <p class="small text-secondary mb-0">${item.eligibility || 'Standard criteria apply.'}</p>
                      </div>
                      <div class="col-md-6">
                        <h6 class="fw-bold text-success mb-1">Estimated Benefits:</h6>
                        <p class="small text-secondary mb-0">${item.benefits || 'Financial/Subsidized supports.'}</p>
                      </div>
                      <div class="col-12">
                        <h6 class="fw-bold text-success mb-2">Required Application Steps:</h6>
                        ${stepsHTML}
                      </div>
                    </div>
                  </div>
                </div>

                <div class="d-flex gap-2 justify-content-end align-items-center mt-3 border-top pt-3">
                  <button type="button" class="btn btn-outline-success btn-sm rounded-pill px-3" data-bs-toggle="collapse" data-bs-target="#eligCollapse${index}">
                    <i class="fas fa-eye me-1"></i> Requirements
                  </button>
                  <a href="${item.apply_url || 'https://www.myscheme.gov.in/'}" target="_blank" class="btn btn-success btn-sm rounded-pill px-4 fw-bold" style="background-color: var(--primary); border: none;">
                    <i class="fas fa-external-link-alt me-1"></i> Apply Online
                  </a>
                </div>
              `;

              const favBtn = card.querySelector('.fav-btn');
              favBtn.addEventListener('click', () => {
                toggleFavorite(item.scheme_id, favBtn);
              });

              resultsDiv.appendChild(card);
            });
          }
        })
        .catch(err => {
          if (placeholder) placeholder.innerHTML = '<div class="alert alert-danger">Error matching schemes.</div>';
          alert('Error matching schemes: ' + err.message);
        });
    });
  }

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
});