// Congo loads this asset when enableCodeCopy is on. Hugo emits pre > code
// directly inside .highlight, including when the block has following siblings.
(() => {
  if (!navigator.clipboard?.writeText) return;
  const labels = document.getElementById('script-bundle').dataset;
  document.querySelectorAll('.highlight pre > code').forEach((code) => {
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'copy-button';
    button.textContent = labels.copy;
    button.setAttribute('aria-live', 'polite');
    let timer;
    button.addEventListener('click', async () => {
      clearTimeout(timer);
      try {
        await navigator.clipboard.writeText(code.textContent);
        button.textContent = labels.copied;
      } catch {
        button.textContent = 'Copy failed';
      }
      timer = setTimeout(() => { button.textContent = labels.copy; }, 2000);
    });
    code.closest('.highlight').prepend(button);
  });
})();
