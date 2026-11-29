async function request(method, url, body, isForm = false) {
  const opts = { method, headers: {} };
  if (body !== undefined) {
    if (isForm) opts.body = body;
    else {
      opts.headers["Content-Type"] = "application/json";
      opts.body = JSON.stringify(body);
    }
  }
  let res;
  try {
    res = await fetch(`/api${url}`, opts);
  } catch {
    throw new Error("Cannot reach the Talk2Clinic server. Is the backend running?");
  }
  const data = await res.json().catch(() => null);
  if (!res.ok) {
    const detail = data?.detail;
    throw new Error(typeof detail === "string" ? detail : `Request failed (${res.status})`);
  }
  return data;
}

export const api = {
  get: (url) => request("GET", url),
  post: (url, body) => request("POST", url, body),
  put: (url, body) => request("PUT", url, body),
  patch: (url, body) => request("PATCH", url, body),
  upload: (url, formData) => request("POST", url, formData, true),
};

export const STATUS_LABEL = {
  created: "Awaiting transcript",
  transcribed: "Transcript ready",
  drafted: "Awaiting clinician approval",
  approved: "Approved",
  rejected: "Rejected",
};

export const INV_LABEL = {
  requested: "Requested",
  awaiting_sample: "Awaiting sample",
  sample_collected: "Sample collected",
  processing: "Processing",
  completed: "Completed",
  result_available: "Result available",
  reviewed: "Reviewed",
  cancelled: "Cancelled",
};
