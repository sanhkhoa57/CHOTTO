// Đặt sáng/tối TRƯỚC khi trang vẽ (CSP của tiện ích cấm script nội tuyến nên tách thành file riêng).
try {
  const saved = localStorage.getItem("chottoTheme");
  const theme = saved === "dark" || saved === "light" ? saved : (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
  document.documentElement.dataset.theme = theme;
} catch { /* chế độ riêng tư: giữ bản sáng */ }
