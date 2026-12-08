import React from "react";
import ReactDOM from "react-dom/client";
import App from "./App";
import { JobsProvider } from "./lib/jobs";
import "./index.css";

ReactDOM.createRoot(document.getElementById("root") as HTMLElement).render(
  <React.StrictMode>
    <JobsProvider>
      <App />
    </JobsProvider>
  </React.StrictMode>,
);
