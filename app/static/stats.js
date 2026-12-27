const stats = JSON.parse(document.getElementById("stats-data").textContent);

function barChart(id, data, horizontal) {
  const canvas = document.getElementById(id);
  if (!canvas) return;
  new Chart(canvas, {
    type: "bar",
    data: { labels: data.labels, datasets: [{ label: "Clicks", data: data.values, backgroundColor: "#2f5d45" }] },
    options: {
      indexAxis: horizontal ? "y" : "x",
      maintainAspectRatio: false,
      plugins: { legend: { display: false } },
      scales: { [horizontal ? "x" : "y"]: { beginAtZero: true, ticks: { precision: 0 } } },
    },
  });
}

barChart("timeline", stats.timeline, false);
["referrers", "devices", "browsers", "countries"].forEach((key) => barChart(key, stats[key], true));
