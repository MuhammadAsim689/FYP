import React from "react";
import ReactDOM from "react-dom/client";
import { BrowserRouter } from "react-router-dom";

import App from "./App";

import "@fontsource-variable/inter";
import "@fontsource-variable/plus-jakarta-sans";
import "./styles/globals.css";
import "./styles/dashboard.css";
import "./styles/Common.css";
import "./styles/Placements.css";
import "bootstrap-icons/font/bootstrap-icons.css";

ReactDOM.createRoot(document.getElementById("root")).render(
  <React.StrictMode>
    <BrowserRouter>
      <App />
    </BrowserRouter>
  </React.StrictMode>
);