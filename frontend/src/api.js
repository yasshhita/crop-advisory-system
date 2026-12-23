async function request(path, options) {
  let res;
  try {
    res = await fetch(path, options);
  } catch (err) {
    if (err.name === "AbortError") throw err;
    throw new Error("Can't reach the server. Check your connection and try again.");
  }
  if (!res.ok) throw new Error(`The server returned an error (${res.status}). Check the form and try again.`);
  return res.json();
}

const post = (path, body, signal) =>
  request(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body), signal });

export const getOptions = () => request("/api/options");
export const getRecommendation = (farm, signal) => post("/api/recommend", farm, signal);
export const getInsight = (farm, signal) => post("/api/insight", farm, signal);
