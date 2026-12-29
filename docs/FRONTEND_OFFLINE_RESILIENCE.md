# Frontend CDN & Offline Resilience

- **CDN Resilience:** Replacing Flaticon icons with local `profile-avatar.svg` and adding `defer` + runtime guards to `Chart.js`, `html2pdf.js`, and `jsPDF` ensures pages render and function when external CDNs are blocked or slow.
- **Scope Boundary:** This provides **CDN-failure resilience** when the local Flask backend is reachable; full offline PWA / Service Worker caching for authenticated workflows is not implemented or claimed.
