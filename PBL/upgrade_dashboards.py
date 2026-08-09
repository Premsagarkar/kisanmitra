import os
import re

configs = {
    'market_prices.html': {
        'title': 'Market Prices Dashboard',
        'icon': 'fa-store',
        'desc': 'Live APMC mandi prices and market trends',
        'stat1_val': '24', 'stat1_lbl': 'Tracked Crops', 'stat1_icon': 'fa-seedling', 'stat1_color': 'success',
        'stat2_val': '5', 'stat2_lbl': 'Saved Mandis', 'stat2_icon': 'fa-building', 'stat2_color': 'info',
        'stat3_val': '14', 'stat3_lbl': 'Recent Searches', 'stat3_icon': 'fa-search', 'stat3_color': 'primary',
        'stat4_val': '2', 'stat4_lbl': 'Price Alerts', 'stat4_icon': 'fa-bell', 'stat4_color': 'warning',
        'orig_header_regex': r'(<div class="d-flex flex-wrap justify-content-between align-items-center mb-4">\s*<div>\s*<h1 class="fw-bold mb-1"><i class="fas fa-store text-warning me-2"></i>{% trans "Live Mandi Prices" %}</h1>\s*<p class="text-muted mb-0">{% trans "Search by crop, state and mandi" %}</p>\s*</div>\s*<a href="{% url \'dashboard\' %}" class="btn btn-outline-secondary btn-sm">\s*<i class="fas fa-arrow-left me-1"></i>{% trans "Dashboard" %}\s*</a>\s*</div>)',
        'orig_header_fallback': r'<div class="d-flex flex-wrap justify-content-between align-items-center mb-4">.*?</div>'
    },
    'disease_detection.html': {
        'title': 'Crop Disease Dashboard',
        'icon': 'fa-camera',
        'desc': 'Scan crop leaves to detect and treat diseases',
        'stat1_val': '8', 'stat1_lbl': 'Scans Performed', 'stat1_icon': 'fa-camera', 'stat1_color': 'primary',
        'stat2_val': '3', 'stat2_lbl': 'Diseases Identified', 'stat2_icon': 'fa-virus', 'stat2_color': 'danger',
        'stat3_val': '92%', 'stat3_lbl': 'Avg. Confidence', 'stat3_icon': 'fa-check-circle', 'stat3_color': 'success',
        'stat4_val': '5', 'stat4_lbl': 'Saved Reports', 'stat4_icon': 'fa-file-alt', 'stat4_color': 'info',
    },
    'smart_advisory.html': {
        'title': 'Crop Recommendation Dashboard',
        'icon': 'fa-seedling',
        'desc': 'Smart crop choices based on your soil and climate',
        'stat1_val': '12', 'stat1_lbl': 'Recommendations Generated', 'stat1_icon': 'fa-lightbulb', 'stat1_color': 'warning',
        'stat2_val': '4', 'stat2_lbl': 'Saved Advisories', 'stat2_icon': 'fa-bookmark', 'stat2_color': 'primary',
        'stat3_val': '95%', 'stat3_lbl': 'Success Rate', 'stat3_icon': 'fa-chart-line', 'stat3_color': 'success',
        'stat4_val': '3', 'stat4_lbl': 'Crop Cycles', 'stat4_icon': 'fa-sync-alt', 'stat4_color': 'info',
    },
    'soil_analysis.html': {
        'title': 'Soil Analysis Dashboard',
        'icon': 'fa-vial',
        'desc': 'Analyze soil nutrients and get fertilizer advice',
        'stat1_val': '4', 'stat1_lbl': 'Tests Conducted', 'stat1_icon': 'fa-flask', 'stat1_color': 'primary',
        'stat2_val': '78/100', 'stat2_lbl': 'Avg. Health Score', 'stat2_icon': 'fa-heartbeat', 'stat2_color': 'success',
        'stat3_val': '15', 'stat3_lbl': 'Fertilizer Plans', 'stat3_icon': 'fa-prescription-bottle', 'stat3_color': 'warning',
        'stat4_val': '2', 'stat4_lbl': 'Farms Tracked', 'stat4_icon': 'fa-map', 'stat4_color': 'info',
    },
    'scheme_eligibility.html': {
        'title': 'Scheme Eligibility Dashboard',
        'icon': 'fa-tasks',
        'desc': 'Discover and apply for government farmer schemes',
        'stat1_val': '8', 'stat1_lbl': 'Eligible Schemes', 'stat1_icon': 'fa-check-double', 'stat1_color': 'success',
        'stat2_val': '₹1.2L', 'stat2_lbl': 'Est. Benefits', 'stat2_icon': 'fa-rupee-sign', 'stat2_color': 'warning',
        'stat3_val': '2', 'stat3_lbl': 'Applications Started', 'stat3_icon': 'fa-file-signature', 'stat3_color': 'primary',
        'stat4_val': '5', 'stat4_lbl': 'Saved Schemes', 'stat4_icon': 'fa-star', 'stat4_color': 'info',
    },
    'chatbot.html': {
        'title': 'Kisan Mitra Chat Dashboard',
        'icon': 'fa-robot',
        'desc': 'Your AI-powered farming assistant',
        'stat1_val': '42', 'stat1_lbl': 'Questions Asked', 'stat1_icon': 'fa-comments', 'stat1_color': 'primary',
        'stat2_val': '6', 'stat2_lbl': 'Topics Covered', 'stat2_icon': 'fa-layer-group', 'stat2_color': 'info',
        'stat3_val': '12', 'stat3_lbl': 'Saved Answers', 'stat3_icon': 'fa-bookmark', 'stat3_color': 'warning',
        'stat4_val': '100%', 'stat4_lbl': 'Availability', 'stat4_icon': 'fa-bolt', 'stat4_color': 'success',
    }
}

TEMPLATE_STR = """  <!-- Module Overview & Navigation -->
  <div class="d-flex flex-wrap justify-content-between align-items-center mb-3">
    <div>
      <h1 class="fw-bold mb-1"><i class="fas {icon} text-{stat1_color} me-2"></i>{{% trans "{title}" %}}</h1>
      <p class="text-muted mb-0">{{% trans "{desc}" %}}</p>
    </div>
    <div class="d-flex gap-2 mt-2 mt-md-0">
      <button class="btn btn-success btn-sm"><i class="fas fa-download me-1"></i>{{% trans "Export Data" %}}</button>
      <a href="{{% url 'dashboard' %}}" class="btn btn-outline-secondary btn-sm">
        <i class="fas fa-arrow-left me-1"></i>{{% trans "Main Dashboard" %}}
      </a>
    </div>
  </div>
  
  <ul class="nav nav-tabs mb-4 border-0" style="border-bottom: 2px solid #e9ecef !important;">
    <li class="nav-item">
      <a class="nav-link active fw-bold border-0 border-bottom border-success text-success" style="border-bottom-width: 3px !important; background: transparent;" href="#">{{% trans "Overview" %}}</a>
    </li>
    <li class="nav-item">
      <a class="nav-link text-muted border-0" href="#">{{% trans "Recent Activity" %}}</a>
    </li>
    <li class="nav-item">
      <a class="nav-link text-muted border-0" href="#">{{% trans "Settings" %}}</a>
    </li>
  </ul>

  <!-- Key Statistics -->
  <div class="row g-3 mb-4">
    <div class="col-6 col-md-3">
      <div class="card border-0 shadow-sm text-center h-100">
        <div class="card-body">
          <i class="fas {stat1_icon} fa-2x text-{stat1_color} mb-2"></i>
          <h3 class="fw-bold mb-0">{stat1_val}</h3>
          <small class="text-muted">{{% trans "{stat1_lbl}" %}}</small>
        </div>
      </div>
    </div>
    <div class="col-6 col-md-3">
      <div class="card border-0 shadow-sm text-center h-100">
        <div class="card-body">
          <i class="fas {stat2_icon} fa-2x text-{stat2_color} mb-2"></i>
          <h3 class="fw-bold mb-0">{stat2_val}</h3>
          <small class="text-muted">{{% trans "{stat2_lbl}" %}}</small>
        </div>
      </div>
    </div>
    <div class="col-6 col-md-3">
      <div class="card border-0 shadow-sm text-center h-100">
        <div class="card-body">
          <i class="fas {stat3_icon} fa-2x text-{stat3_color} mb-2"></i>
          <h3 class="fw-bold mb-0">{stat3_val}</h3>
          <small class="text-muted">{{% trans "{stat3_lbl}" %}}</small>
        </div>
      </div>
    </div>
    <div class="col-6 col-md-3">
      <div class="card border-0 shadow-sm text-center h-100">
        <div class="card-body">
          <i class="fas {stat4_icon} fa-2x text-{stat4_color} mb-2"></i>
          <h3 class="fw-bold mb-0">{stat4_val}</h3>
          <small class="text-muted">{{% trans "{stat4_lbl}" %}}</small>
        </div>
      </div>
    </div>
  </div>"""

def replace_top_header():
    base_dir = r"c:\Users\Prem.C.Sagarkar\Desktop\BASH\PBL\AgroSathiDjango\agro\templates"
    for filename, cfg in configs.items():
        filepath = os.path.join(base_dir, filename)
        if not os.path.exists(filepath):
            continue
        
        with open(filepath, "r", encoding="utf-8") as f:
            content = f.read()

        # Find the first d-flex flex-wrap ... mb-4
        match = re.search(r'(<div class="d-flex flex-wrap justify-content-between align-items-center mb-4">.*?</div>)', content, flags=re.DOTALL)
        if match:
            new_header = TEMPLATE_STR.format(**cfg)
            content = content.replace(match.group(1), new_header)
            with open(filepath, "w", encoding="utf-8") as f:
                f.write(content)
            print(f"Updated {filename}")
        else:
            print(f"Could not find header in {filename}")

if __name__ == "__main__":
    replace_top_header()
