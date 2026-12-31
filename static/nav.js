/* Shared Unified Header Dropdown & Mobile Menu */
(function () {
  const dropdown = document.getElementById("portalsDropdown");
  const dropdownBtn = document.getElementById("portalsDropdownBtn");
  const mobileBtn = document.getElementById("mobileNavToggle");
  const headerNav = document.getElementById("mainHeaderNav");

  if (dropdown && dropdownBtn) {
    dropdownBtn.addEventListener("click", (e) => {
      e.stopPropagation();
      const isOpen = dropdown.classList.toggle("open");
      dropdownBtn.setAttribute("aria-expanded", String(isOpen));
    });

    document.addEventListener("click", (e) => {
      if (!dropdown.contains(e.target)) {
        dropdown.classList.remove("open");
        dropdownBtn.setAttribute("aria-expanded", "false");
      }
    });
  }

  if (mobileBtn && headerNav) {
    mobileBtn.addEventListener("click", () => {
      const open = headerNav.classList.toggle("mobile-open");
      mobileBtn.setAttribute("aria-expanded", String(open));
    });
  }
})();
