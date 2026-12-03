"use strict";

const destination = new URL("https://jp1309.github.io/imf-monitor/");
destination.search = location.search;
if (location.hostname === "jp1309.github.io" && destination.searchParams.get("legacy") !== "1") {
  destination.searchParams.set("pais", document.currentScript.dataset.country);
  destination.hash = location.hash;
  location.replace(destination);
}
