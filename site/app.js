const css = getComputedStyle(document.documentElement);
const color = (name) => css.getPropertyValue(`--${name}`).trim();

const form = document.querySelector("#controls");
const viewButtons = document.querySelectorAll("[data-view]");
const isNarrow = () => window.matchMedia("(max-width: 720px)").matches;

const VIEWS = {
  belgium: {
    bounds: [[2.5, 49.45], [6.45, 51.55]],
    drive: "any",
    layers: ["arrest"],
  },
  antwerp: {
    bounds: [[4.4, 51.225], [4.475, 51.265]],
    drive: "none",
    layers: ["arrest", "aed", "walk_aed", "proposed"],
  },
};

// Point layers, with their popup title and the letter drawn on the marker.
const POINTS = {
  hospital: { title: "Hospital", letter: "H" },
  ambulance: { title: "Ambulance", letter: "A" },
  mug: { title: "MUG", letter: "M" },
  pit: { title: "PIT", letter: "P" },
  aed: { title: "AED" },
  proposed: { title: "Proposed AED" },
};

const map = new maplibregl.Map({
  container: "map",
  style: "https://basemaps.cartocdn.com/gl/positron-gl-style/style.json",
  bounds: VIEWS.belgium.bounds,
  fitBoundsOptions: { padding: mapPadding() },
  maxBounds: [[-3, 47], [12, 54]],
});
map.addControl(new maplibregl.NavigationControl({ showCompass: false }), "top-right");
map.addControl(new maplibregl.ScaleControl(), "bottom-right");

const popup = new maplibregl.Popup({ closeButton: false, maxWidth: "260px", offset: 10 });

/** Keep the area of interest clear of the panel. */
function mapPadding() {
  return isNarrow() ? 20 : { top: 40, right: 60, bottom: 40, left: 390 };
}

function addArea(name, fill, below) {
  map.addSource(name, { type: "geojson", data: `data/${name}.geojson` });
  const layout = { visibility: "none" };
  map.addLayer(
    { id: name, type: "fill", source: name, layout, paint: { "fill-color": fill, "fill-opacity": 0.2 } },
    below,
  );
  map.addLayer(
    { id: `${name}-line`, type: "line", source: name, layout, paint: { "line-color": fill, "line-width": ["interpolate", ["linear"], ["zoom"], 7, 0.75, 11, 1.75] } },
    below,
  );
}

/** Show interventions as a heatmap when zoomed out and as circles when zoomed in. */
function addArrests(below) {
  map.addSource("arrest", { type: "geojson", data: "data/arrest.geojson" });
  const layout = { visibility: "none" };
  map.addLayer(
    {
      id: "arrest-heat",
      type: "heatmap",
      source: "arrest",
      maxzoom: 12,
      layout,
      paint: {
        "heatmap-weight": ["get", "count"],
        "heatmap-intensity": ["interpolate", ["linear"], ["zoom"], 6, 0.025, 12, 0.4],
        "heatmap-radius": ["interpolate", ["linear"], ["zoom"], 6, 9, 12, 26],
        "heatmap-opacity": ["interpolate", ["linear"], ["zoom"], 11, 0.75, 12, 0],
        "heatmap-color": [
          "interpolate", ["linear"], ["heatmap-density"],
          0, "rgba(251, 208, 207, 0)", 0.2, "#fbd0cf", 0.6, "#ec4647", 1, "#8f1d1e",
        ],
      },
    },
    below,
  );
  map.addLayer({
    id: "arrest",
    type: "circle",
    source: "arrest",
    minzoom: 11,
    layout,
    paint: {
      "circle-color": "#ec4647",
      "circle-radius": ["interpolate", ["linear"], ["get", "count"], 1, 4, 12, 12],
      "circle-opacity": ["interpolate", ["linear"], ["zoom"], 11, 0, 12, 0.55],
    },
  });
}

function addPoints(name, { letter }) {
  map.addSource(name, { type: "geojson", data: `data/${name}.geojson` });
  const [small, large] = letter ? [3.5, 9] : [2, 6];
  const layout = { visibility: "none" };
  map.addLayer({
    id: name,
    type: "circle",
    source: name,
    layout,
    paint: {
      "circle-color": color(name),
      "circle-radius": ["interpolate", ["linear"], ["zoom"], 7, small, 12, large],
      "circle-stroke-color": "#ffffff",
      "circle-stroke-width": ["interpolate", ["linear"], ["zoom"], 7, 0.75, 12, 1.5],
    },
  });
  if (letter) {
    map.addLayer({
      id: `${name}-letter`,
      type: "symbol",
      source: name,
      minzoom: 9.5,
      layout: {
        ...layout,
        "text-field": letter,
        "text-font": ["Montserrat SemiBold", "Open Sans Semibold", "Noto Sans Regular"],
        "text-size": 11,
        "text-allow-overlap": true,
      },
      paint: { "text-color": "#ffffff" },
    });
  }
}

function setVisible(ids, visible) {
  for (const id of ids) {
    if (map.getLayer(id)) {
      map.setLayoutProperty(id, "visibility", visible ? "visible" : "none");
    }
  }
}

/** Make the map match the controls. */
function updateLayers() {
  popup.remove();
  for (const { name, checked } of form.querySelectorAll("[type=checkbox]")) {
    setVisible([name, `${name}-line`, `${name}-letter`, `${name}-heat`], checked);
  }
  setVisible(["walk_proposed", "walk_proposed-line"], form.elements.proposed.checked);
  for (const { value } of form.elements.drive) {
    setVisible([`drive_${value}`, `drive_${value}-line`], form.elements.drive.value === value);
  }
}

function markView(name) {
  for (const button of viewButtons) {
    button.setAttribute("aria-pressed", button.dataset.view === name);
  }
}

function applyView(name) {
  const view = VIEWS[name];
  form.elements.drive.value = view.drive;
  for (const input of form.querySelectorAll("[type=checkbox]")) {
    input.checked = view.layers.includes(input.name);
  }
  markView(name);
}

function addPopups() {
  const layers = ["arrest", ...Object.keys(POINTS)];

  function showPopup({ point }) {
    const [feature] = map.queryRenderedFeatures(point, { layers });
    map.getCanvas().style.cursor = feature ? "pointer" : "";
    if (!feature) {
      popup.remove();
      return;
    }
    const { label = "", count } = feature.properties;
    const title = document.createElement("strong");
    title.textContent =
      feature.layer.id === "arrest" ? "Cardiac arrest" : POINTS[feature.layer.id].title;
    const content = document.createElement("div");
    content.append(title, count ? `${count} intervention${count > 1 ? "s" : ""}` : label);
    popup.setLngLat(feature.geometry.coordinates).setDOMContent(content).addTo(map);
  }

  map.on("mousemove", showPopup);
  map.on("click", showPopup);
}

/** Show how many locations or interventions each layer contains. */
async function showCounts() {
  for (const name of ["arrest", ...Object.keys(POINTS)]) {
    const { features } = await map.getSource(name).getData();
    const total = features.reduce((sum, { properties }) => sum + (properties.count ?? 1), 0);
    form.elements[name].closest("label").querySelector("output").textContent =
      total.toLocaleString("en");
  }
}

applyView("belgium");

map.on("load", () => {
  // Draw areas below the place names.
  const baseLayers = map.getStyle().layers;
  const firstLabel = baseLayers[baseLayers.findLastIndex(({ type }) => type !== "symbol") + 1].id;
  addArrests(firstLabel);
  for (const vehicle of ["any", "ambulance", "mug", "pit"]) {
    addArea(`drive_${vehicle}`, color("drive"), firstLabel);
  }
  addArea("walk_aed", color("aed"), firstLabel);
  addArea("walk_proposed", color("proposed"), firstLabel);
  for (const [name, options] of Object.entries(POINTS)) {
    addPoints(name, options);
  }

  updateLayers();
  addPopups();
  showCounts();

  form.addEventListener("change", () => {
    markView(null);
    updateLayers();
  });
  for (const button of viewButtons) {
    button.addEventListener("click", () => {
      applyView(button.dataset.view);
      updateLayers();
      map.fitBounds(VIEWS[button.dataset.view].bounds, { padding: mapPadding() });
    });
  }
});
