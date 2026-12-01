// KisanMitra Weather Forecast Client JS

document.addEventListener('DOMContentLoaded', () => {
  const container = document.querySelector('[data-default-city]');
  const defaultCity = container ? container.getAttribute('data-default-city') : 'Bengaluru';
  
  const weatherForm = document.getElementById('weatherForm');
  const cityInput = document.getElementById('cityInput');
  const getWeatherBtn = document.getElementById('getWeatherBtn');
  const geoBtn = document.getElementById('geoBtn');
  const weatherLoading = document.getElementById('weatherLoading');
  const weatherResults = document.getElementById('weatherResults');
  const weatherError = document.getElementById('weatherError');

  // DOM Elements to update
  const cityNameEl = document.getElementById('cityName');
  const tempEl = document.getElementById('currentTemp');
  const descEl = document.getElementById('currentCondition');
  const humidityEl = document.getElementById('currentHumidity');
  const windEl = document.getElementById('currentWind');
  const rainEl = document.getElementById('currentRain');
  const uvEl = document.getElementById('currentUV');
  const iconEl = document.getElementById('currentIcon');
  const hourlyContainer = document.getElementById('hourlyContainer');
  const weeklyContainer = document.getElementById('weeklyContainer');

  const fetchWeather = (params) => {
    if (weatherLoading) weatherLoading.classList.remove('d-none');
    if (weatherError) weatherError.classList.add('d-none');
    
    const csrf = (document.querySelector('[name=csrfmiddlewaretoken]') ? document.querySelector('[name=csrfmiddlewaretoken]').value : '');

    fetch('/api/weather/', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'X-CSRFToken': csrf
      },
      body: JSON.stringify({
        ...params,
        language_code: window.AGRO_LANG || 'en'
      })
    })
      .then(res => {
        if (res.ok) return res.json();
        return res.json().then(e => { throw new Error(e.error || 'Failed to fetch weather') });
      })
      .then(data => {
        if (weatherLoading) weatherLoading.classList.add('d-none');
        
        // Update current weather card
        if (cityNameEl) cityNameEl.textContent = `${data.city || params.city}, ${data.country || ''}`;
        
        const curr = data.current || {};
        if (tempEl) tempEl.textContent = `${(curr.temp !== null && curr.temp !== undefined ? curr.temp : '--')}°C`;
        if (descEl) descEl.textContent = curr.weather || 'Unknown';
        if (humidityEl) humidityEl.textContent = `${(curr.humidity !== null && curr.humidity !== undefined ? curr.humidity : '--')}%`;
        const windVal = curr.wind_speed !== undefined && curr.wind_speed !== null ? curr.wind_speed : null;
        if (windEl) windEl.textContent = windVal !== null ? `${windVal} km/h` : '—';
        if (rainEl) rainEl.textContent = `${(curr.rain_chance !== null && curr.rain_chance !== undefined ? curr.rain_chance : '--')}%`;
        if (uvEl) uvEl.textContent = curr.uv_index ? `${curr.uv_index} ${getUVLabel(curr.uv_index)}` : '--';
        
        if (iconEl && curr.icon_url) {
          iconEl.innerHTML = `<img src="${curr.icon_url}" alt="Weather Icon" style="width: 72px;">`;
        }

        // Render Hourly slider
        if (hourlyContainer && data.hourly && data.hourly.length > 0) {
          hourlyContainer.innerHTML = '';
          data.hourly.forEach((h, idx) => {
            const item = document.createElement('div');
            item.className = `weather-timeline-item ${idx === 0 ? 'active' : ''}`;
            item.innerHTML = `
              <span class="small text-muted mb-1">${h.time}</span>
              ${h.icon_url ? `<img src="${h.icon_url}" style="width: 32px;" alt="">` : '<i class="fas fa-cloud text-success"></i>'}
              <span class="fw-bold mt-1 small">${h.temp}°C</span>
            `;
            hourlyContainer.appendChild(item);
          });
        }

        // Render 7-day forecast list
        const forecastList = data.forecast || data.daily || [];
        if (weeklyContainer && forecastList.length > 0) {
          weeklyContainer.innerHTML = '';
          forecastList.forEach(d => {
            const dayName = d.day || (d.date ? new Date(d.date).toLocaleDateString(window.AGRO_LANG || 'en', { weekday: 'long' }) : 'Unknown');
            const row = document.createElement('div');
            row.className = 'forecast-day-row';
            row.innerHTML = `
              <span class="fw-semibold small" style="width: 100px;">${dayName}</span>
              <div class="d-flex align-items-center gap-2 small">
                ${d.icon_url ? `<img src="${d.icon_url}" style="width: 24px;" alt="">` : '<i class="fas fa-cloud text-success"></i>'}
                <span>${d.weather || d.summary || ''}</span>
              </div>
              <div class="small">
                <span class="fw-bold text-dark">${d.temp_max}°C</span>
                <span class="text-muted ms-2">${d.temp_min}°C</span>
              </div>
            `;
            weeklyContainer.appendChild(row);
          });
        }
      })
      .catch(err => {
        if (weatherLoading) weatherLoading.classList.add('d-none');
        if (weatherError) {
          weatherError.textContent = err.message || 'Error loading live weather forecast.';
          weatherError.classList.remove('d-none');
        }
      });
  };

  const getUVLabel = (uv) => {
    if (uv <= 2) return 'Low';
    if (uv <= 5) return 'Moderate';
    if (uv <= 7) return 'High';
    if (uv <= 10) return 'Very High';
    return 'Extreme';
  };

  // Initial fetch on page load - subscribe to shared location store
  let initialFetched = false;
  console.log('[weather.js] Subscribing to window.KisanMitraLocation on page load...');
  if (window.KisanMitraLocation) {
    console.log('[weather.js] current window.KisanMitraLocation status:', window.KisanMitraLocation.status);
    window.KisanMitraLocation.subscribe(loc => {
      console.log('[weather.js] Location subscription triggered. Status:', loc.status);
      if (initialFetched) {
        console.log('[weather.js] Already performed initial fetch. Skipping.');
        return;
      }
      if (loc.status === 'resolved' && loc.latitude && loc.longitude) {
        console.log(`[weather.js] Location resolved to coords: lat=${loc.latitude}, lon=${loc.longitude}, city=${loc.city}. Triggering weather fetch...`);
        initialFetched = true;
        fetchWeather({ lat: loc.latitude, lon: loc.longitude, city: loc.city });
      } else if (loc.status === 'failed') {
        console.log(`[weather.js] Location failed. Falling back to defaultCity: "${defaultCity}". Triggering weather fetch...`);
        initialFetched = true;
        fetchWeather({ city: defaultCity });
      }
    });
    // Set a timeout fallback in case it remains in loading state too long
    setTimeout(() => {
      if (!initialFetched) {
        console.log('[weather.js] Location resolution timed out (2000ms). Falling back to defaultCity:', defaultCity);
        initialFetched = true;
        fetchWeather({ city: defaultCity });
      }
    }, 2000);
  } else {
    console.log('[weather.js] window.KisanMitraLocation not found. Fetching defaultCity:', defaultCity);
    fetchWeather({ city: defaultCity });
  }

  // Handle manual city search
  if (getWeatherBtn) {
    getWeatherBtn.addEventListener('click', () => {
      const city = cityInput.value.trim();
      console.log('[weather.js] Search button clicked. cityInput value:', city);
      if (city) {
        fetchWeather({ city });
      }
    });
  }

  // Handle GPS location tracking
  if (geoBtn) {
    geoBtn.addEventListener('click', () => {
      console.log('[weather.js] Location button (geoBtn) clicked.');
      if (navigator.geolocation) {
        console.log('[weather.js] navigator.geolocation exists. Requesting position...');
        navigator.geolocation.getCurrentPosition(
          (pos) => {
            const lat = pos.coords.latitude;
            const lon = pos.coords.longitude;
            console.log(`[weather.js] GPS button success callback: lat=${lat}, lon=${lon}`);
            
            // Client-side geocoding via Nominatim to ensure we get a real name
            const url = `https://nominatim.openstreetmap.org/reverse?format=json&lat=${lat}&lon=${lon}`;
            fetch(url)
              .then(res => {
                if (!res.ok) throw new Error('OSM Reverse Geocoding failed');
                return res.json();
              })
              .then(data => {
                const addr = data.address || {};
                const city = addr.city || addr.town || addr.village || addr.suburb || addr.county || 'Unknown City';
                fetchWeather({ lat, lon, city });
              })
              .catch(err => {
                console.warn('[weather.js] OSM Geocoding failed during manual trigger, falling back:', err);
                fetchWeather({ lat, lon });
              });
          },
          (err) => {
            console.error('[weather.js] GPS button error callback:', err.code, err.message);
            alert('Location permission denied or unavailable. Please type your city name manually.');
          }
        );
      } else {
        console.error('[weather.js] Geolocation not supported by browser.');
        alert('Geolocation is not supported by your browser.');
      }
    });
  }
});