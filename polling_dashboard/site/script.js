const DATA_SOURCES = [
  {
    url: "../data/site_a.csv",
    parser: parseCsv,
    source: "PeilerNL",
  },
  {
    url: "../data/site_b.json",
    parser: parseJson,
    source: "DataPeil",
  },
];

const state = {
  data: [],
  filtered: [],
};

const elements = {
  raceSelect: document.getElementById("race-select"),
  sourceSelect: document.getElementById("source-select"),
  startDate: document.getElementById("start-date"),
  endDate: document.getElementById("end-date"),
  download: document.getElementById("download-button"),
  summary: document.getElementById("summary"),
  tableHead: document.querySelector("#results-table thead"),
  tableBody: document.querySelector("#results-table tbody"),
};

init();

async function init() {
  try {
    const datasets = await Promise.all(
      DATA_SOURCES.map(async (source) => {
        const response = await fetch(source.url);
        if (!response.ok) {
          throw new Error(`Kan ${source.url} niet laden`);
        }
        const raw = source.url.endsWith(".json")
          ? await response.json()
          : await response.text();
        return source.parser(raw, source.source);
      })
    );

    state.data = datasets.flat().sort((a, b) => new Date(a.date) - new Date(b.date));

    setupFilters(state.data);
    attachEvents();
    update();
  } catch (error) {
    console.error(error);
    renderError(error.message);
  }
}

function parseCsv(text, source) {
  const [headerLine, ...rows] = text.trim().split(/\r?\n/);
  const headers = headerLine.split(",");
  return rows
    .map((line) => {
      const cols = line.split(",");
      const record = Object.fromEntries(
        headers.map((key, index) => [key, cols[index] ?? ""])
      );
      return {
        date: record.date,
        race: record.race,
        candidate: record.candidate,
        party: record.party,
        support: Number(record.support),
        pollster: record.pollster,
        sample_size: Number(record.sample_size),
        source,
      };
    })
    .filter((row) => row.date && row.candidate);
}

function parseJson(json, source) {
  return json
    .map((entry) => {
      return entry.results.map((result) => ({
        date: entry.date,
        race: entry.race,
        candidate: result.candidate,
        party: result.party,
        support: Number(result.support),
        pollster: entry.pollster,
        sample_size: Number(entry.sample_size),
        source,
      }));
    })
    .flat();
}

function setupFilters(data) {
  if (!data.length) {
    return;
  }
  const races = Array.from(new Set(data.map((d) => d.race))).sort();
  const sources = Array.from(new Set(data.map((d) => d.source))).sort();

  races.forEach((race, index) => {
    const option = document.createElement("option");
    option.value = race;
    option.textContent = race;
    if (index === 0) option.selected = true;
    elements.raceSelect.append(option);
  });

  sources.forEach((source) => {
    const option = document.createElement("option");
    option.value = source;
    option.textContent = source;
    option.selected = true;
    elements.sourceSelect.append(option);
  });

  const dates = data.map((d) => new Date(d.date));
  const minDate = new Date(Math.min(...dates));
  const maxDate = new Date(Math.max(...dates));
  const toInputDate = (d) => d.toISOString().split("T")[0];

  elements.startDate.value = toInputDate(minDate);
  elements.startDate.min = toInputDate(minDate);
  elements.startDate.max = toInputDate(maxDate);

  elements.endDate.value = toInputDate(maxDate);
  elements.endDate.min = toInputDate(minDate);
  elements.endDate.max = toInputDate(maxDate);
}

function attachEvents() {
  [
    elements.raceSelect,
    elements.sourceSelect,
    elements.startDate,
    elements.endDate,
  ].forEach((el) => el.addEventListener("change", update));

  elements.download.addEventListener("click", handleDownload);
}

function update() {
  const selectedRace = elements.raceSelect.value || null;
  const selectedSources = Array.from(elements.sourceSelect.selectedOptions).map(
    (option) => option.value
  );

  let startDate = elements.startDate.value
    ? new Date(elements.startDate.value)
    : null;
  let endDate = elements.endDate.value ? new Date(elements.endDate.value) : null;

  if (startDate && endDate && startDate > endDate) {
    [startDate, endDate] = [endDate, startDate];
    elements.startDate.value = formatDate(startDate);
    elements.endDate.value = formatDate(endDate);
  }

  state.filtered = state.data.filter((row) => {
    if (selectedRace && row.race !== selectedRace) return false;
    if (selectedSources.length && !selectedSources.includes(row.source)) return false;
    const currentDate = new Date(row.date);
    if (startDate && currentDate < startDate) return false;
    if (endDate && currentDate > endDate) return false;
    return true;
  });

  renderSummary(selectedRace);
  renderChart();
  renderTable();
}

function renderSummary(selectedRace) {
  elements.summary.innerHTML = "";
  const template = document.getElementById("summary-card-template");

  const addCard = (label, value, detail = "") => {
    const card = template.content.cloneNode(true);
    card.querySelector(".summary-card__label").textContent = label;
    card.querySelector(".summary-card__value").textContent = value;
    card.querySelector(".summary-card__detail").textContent = detail;
    elements.summary.append(card);
  };

  const total = state.filtered.length;
  addCard("Waarnemingen", total.toLocaleString("nl-NL"));

  const uniquePolls = new Set(
    state.filtered.map((row) => `${row.race}|${row.pollster}|${row.date}|${row.source}`)
  );
  addCard("Unieke peilingen", uniquePolls.size.toLocaleString("nl-NL"));

  const sources = new Set(state.filtered.map((row) => row.source));
  addCard("Actieve bronnen", sources.size.toLocaleString("nl-NL"));

  const latestDate = state.filtered.length
    ? state.filtered.reduce((latest, row) =>
        new Date(row.date) > new Date(latest.date) ? row : latest
      ).date
    : "-";
  addCard("Laatste peiling", latestDate === "-" ? "-" : formatDate(latestDate));

  const leaderboard = computeLeaderboard(selectedRace);
  const leader = leaderboard[0];
  if (leader) {
    const runnerUp = leaderboard[1];
    const detail = runnerUp
      ? `+${(leader.mean - runnerUp.mean).toFixed(1)}% vs ${runnerUp.candidate}`
      : "Beste gemiddelde steun";
    addCard("Koploper", leader.candidate, detail);
  } else {
    addCard("Koploper", "-", "Geen gegevens");
  }
}

function computeLeaderboard(selectedRace) {
  if (!state.filtered.length) return [];
  const groups = new Map();

  state.filtered
    .filter((row) => !selectedRace || row.race === selectedRace)
    .forEach((row) => {
      const key = row.candidate;
      if (!groups.has(key)) {
        groups.set(key, []);
      }
      groups.get(key).push(row.support);
    });

  return Array.from(groups.entries())
    .map(([candidate, supports]) => ({
      candidate,
      mean: supports.reduce((sum, value) => sum + value, 0) / supports.length,
    }))
    .sort((a, b) => b.mean - a.mean);
}

function renderChart() {
  const container = document.getElementById("support-chart");

  if (!state.filtered.length) {
    Plotly.react(container, [], {
      title: "Geen data voor deze selectie",
      xaxis: { title: "Datum" },
      yaxis: { title: "Steun (%)" },
      annotations: [
        {
          text: "Pas de filters aan om resultaten te zien",
          xref: "paper",
          yref: "paper",
          x: 0.5,
          y: 0.5,
          showarrow: false,
        },
      ],
    });
    return;
  }

  const grouped = new Map();
  state.filtered.forEach((row) => {
    const key = `${row.candidate}|${row.source}`;
    if (!grouped.has(key)) {
      grouped.set(key, {
        candidate: row.candidate,
        source: row.source,
        x: [],
        y: [],
        pollster: [],
        sample: [],
      });
    }
    const trace = grouped.get(key);
    trace.x.push(row.date);
    trace.y.push(row.support);
    trace.pollster.push(row.pollster);
    trace.sample.push(row.sample_size);
  });

  const traces = Array.from(grouped.values()).map((trace) => ({
    x: trace.x,
    y: trace.y,
    mode: "lines+markers",
    name: `${trace.candidate} – ${trace.source}`,
    hovertemplate:
      "<b>%{text}</b><br>Datum: %{x}<br>Steun: %{y}%<br>Steekproef: %{customdata}<extra></extra>",
    text: trace.pollster,
    customdata: trace.sample,
  }));

  Plotly.react(container, traces, {
    margin: { t: 40, r: 20, b: 60, l: 60 },
    legend: { orientation: "h", x: 0, y: 1.1 },
    xaxis: { title: "Datum" },
    yaxis: { title: "Steun (%)", rangemode: "tozero" },
    hovermode: "x unified",
    template: "plotly_white",
  });
}

function renderTable() {
  elements.tableHead.innerHTML = "";
  elements.tableBody.innerHTML = "";

  if (!state.filtered.length) {
    const row = document.createElement("tr");
    const cell = document.createElement("td");
    cell.colSpan = 7;
    cell.className = "empty-state";
    cell.textContent = "Geen resultaten voor deze selectie.";
    row.append(cell);
    elements.tableBody.append(row);
    return;
  }

  const columns = [
    { key: "race", label: "Race" },
    { key: "date", label: "Datum" },
    { key: "source", label: "Bron" },
    { key: "pollster", label: "Peiler" },
    { key: "candidate", label: "Partij" },
    { key: "support", label: "Steun (%)" },
    { key: "sample_size", label: "Steekproef" },
  ];

  const headerRow = document.createElement("tr");
  columns.forEach((column) => {
    const th = document.createElement("th");
    th.textContent = column.label;
    headerRow.append(th);
  });
  elements.tableHead.append(headerRow);

  const rows = [...state.filtered].sort(
    (a, b) => new Date(b.date) - new Date(a.date)
  );
  rows.forEach((row) => {
    const tr = document.createElement("tr");
    columns.forEach((column) => {
      const td = document.createElement("td");
      let value = row[column.key];
      if (column.key === "support") {
        const numeric = Number(value);
        value = Number.isFinite(numeric) ? `${numeric.toFixed(1)}%` : value;
      }
      if (column.key === "sample_size" && value) {
        const sample = Number(value);
        value = Number.isFinite(sample) ? sample.toLocaleString("nl-NL") : value;
      }
      if (column.key === "date") {
        value = formatDate(value);
      }
      td.textContent = value;
      tr.append(td);
    });
    elements.tableBody.append(tr);
  });
}

function handleDownload() {
  if (!state.filtered.length) {
    alert("Geen data om te downloaden voor deze selectie.");
    return;
  }

  const header = [
    "date",
    "race",
    "candidate",
    "party",
    "support",
    "pollster",
    "sample_size",
    "source",
  ];

  const csv = [
    header.join(","),
    ...state.filtered.map((row) =>
      header
        .map((key) => {
          if (key === "support") {
            const numeric = Number(row[key]);
            return Number.isFinite(numeric) ? numeric.toFixed(1) : row[key];
          }
          return row[key];
        })
        .join(",")
    ),
  ].join("\n");

  const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = "gecombineerde_peilingen.csv";
  document.body.append(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

function renderError(message) {
  const container = document.querySelector("main");
  container.innerHTML = `<p class="empty-state">${message}</p>`;
}

function formatDate(value) {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toISOString().split("T")[0];
}
