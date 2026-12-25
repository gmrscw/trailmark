const copyButton = document.getElementById("copy");
if (copyButton) {
  copyButton.addEventListener("click", async () => {
    const text = document.getElementById("short_url").textContent;
    try {
      await navigator.clipboard.writeText(text);
      copyButton.textContent = "Copied";
    } catch {
      copyButton.textContent = "Copy failed";
    }
  });
}
