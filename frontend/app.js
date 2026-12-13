// Render untrusted model output as text, never as HTML.
const $ = id => document.getElementById(id);
async function submit(form, path, body, json) {
  const button = form.querySelector("button");
  const token = $("token").value;
  if (!token) { $("status").textContent = "Enter your application token."; return; }
  button.disabled = true;
  $("status").textContent = "Processing request...";
  $("result").textContent = "";
  try {
    const headers = {Authorization: "Bearer " + token};
    if (json) headers["Content-Type"] = "application/json";
    const response = await fetch(path, {method:"POST", headers, body, signal: AbortSignal.timeout(60000)});
    const data = await response.json();
    if (!response.ok) throw new Error(typeof data.detail === "string" ? data.detail : "Request failed");
    $("result").textContent = JSON.stringify(data, null, 2);
    $("status").textContent = "Completed";
  } catch (error) {
    $("status").textContent = error.message || "Request failed";
  } finally { button.disabled = false; }
}
$("question-form").addEventListener("submit", event => {
  event.preventDefault();
  submit(event.currentTarget, "/api/analyze", JSON.stringify({question:$("question").value}), true);
});
$("csv-form").addEventListener("submit", event => {
  event.preventDefault();
  const body = new FormData();
  body.append("file", $("csv").files[0]);
  submit(event.currentTarget, "/api/profile", body, false);
});
