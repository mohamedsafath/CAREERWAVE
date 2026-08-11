let pieChartInstance = null;
let lineChartInstance = null;
let barChartInstance = null;

async function fetchDashboardData(force = false) {
  try {
    const url = force ? '/api/cwi-dashboard?force_refresh=true' : '/api/cwi-dashboard';
    const res = await fetch(url);
    return await res.json();
  } catch (err) {
    return null;
  }
}

async function renderDashboard(force = false) {
  const data = await fetchDashboardData(force);
  if (!data || data.error || !data.career_labels) {
    const container = document.querySelector('.dashboard-container');
    if (container && !document.getElementById('dash_err_msg')) {
      container.innerHTML += `<div id='dash_err_msg' style='color:red; margin-top: 15px;'>Error: Could not load dashboard data.</div>`;
    }
    return;
  }

  if (pieChartInstance) pieChartInstance.destroy();
  if (lineChartInstance) lineChartInstance.destroy();
  if (barChartInstance) barChartInstance.destroy();

  // Pie chart: Career distribution
  const ctxPie = document.getElementById('careerPie').getContext('2d');
  pieChartInstance = new Chart(ctxPie, {
    type: 'doughnut',
    data: {
      labels: data.career_labels,
      datasets: [{
        data: data.career_counts,
        backgroundColor: [
          '#0072ff','#43e97b','#ffd200','#ff5858','#38f9d7','#f7971e','#00c6ff','#f857a6','#43e97b','#0072ff','#ffd200','#ff5858'
        ],
        borderColor: '#fff',
        borderWidth: 2,
        hoverOffset: 8
      }]
    },
    options: {
      cutout: '60%',
      plugins: {
        title: {
          display: true,
          text: 'Career Distribution',
          color: '#222',
          font: { size: 18, weight: 'bold' }
        },
        legend: {
          position: 'bottom',
          labels: { color: '#222', font: { size: 14 } }
        }
      }
    }
  });

  // Line chart: Average CWI per career
  const ctxLine = document.getElementById('cwiLine').getContext('2d');
  lineChartInstance = new Chart(ctxLine, {
    type: 'line',
    data: {
      labels: data.career_labels,
      datasets: [{
        label: 'Avg CWI',
        data: data.cwi_avgs,
        borderColor: '#0072ff',
        fill: false
      }]
    },
    options: {
      plugins: {
        title: {
          display: true,
          text: 'Average CWI per Career',
          color: '#222',
          font: { size: 18, weight: 'bold' }
        },
        legend: { display: false }
      }
    }
  });

  // Bar chart: Feature averages
  const ctxBar = document.getElementById('featureBar').getContext('2d');
  barChartInstance = new Chart(ctxBar, {
    type: 'bar',
    data: {
      labels: data.feature_labels,
      datasets: [{
        label: 'Feature Avg',
        data: data.feature_avgs,
        backgroundColor: '#43e97b'
      }]
    },
    options: {
      plugins: {
        title: {
          display: true,
          text: 'Feature Averages',
          color: '#222',
          font: { size: 18, weight: 'bold' }
        },
        legend: { display: false }
      }
    }
  });
}

window.renderDashboard = renderDashboard;

window.addEventListener('DOMContentLoaded', () => {
  renderDashboard(false);
});
