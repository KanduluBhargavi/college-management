// theme.js — shared dark mode logic for all pages
(function(){
  const DARK = 'dark';
  const key  = 'edunexus_theme';

  // Apply theme immediately on load (before page renders) to avoid flash
  function applyTheme(theme){
    document.documentElement.setAttribute('data-theme', theme);
    localStorage.setItem(key, theme);
  }

  // On load, restore saved preference
  const saved = localStorage.getItem(key) || 'light';
  applyTheme(saved);

  // Expose toggle globally
  window.toggleTheme = function(){
    const current = document.documentElement.getAttribute('data-theme');
    applyTheme(current === DARK ? 'light' : DARK);
    // Update all toggle button icons on the page
    updateIcons();
  };

  window.getCurrentTheme = function(){
    return document.documentElement.getAttribute('data-theme');
  };

  function updateIcons(){
    const isDark = document.documentElement.getAttribute('data-theme') === DARK;
    document.querySelectorAll('.theme-toggle').forEach(btn => {
      btn.innerHTML = isDark ? '☀️' : '🌙';
      btn.title = isDark ? 'Switch to Light Mode' : 'Switch to Dark Mode';
    });
  }

  // Run updateIcons after DOM is ready
  document.addEventListener('DOMContentLoaded', updateIcons);
})();