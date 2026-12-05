# Chart.js (lokal)

Dashboard (`/hisobotlar/`) diagrammalari uchun BITTA Chart.js fayli kerak:

    static/vendor/chartjs/chart.umd.min.js

Olish (bir marta, internet bor kompyuterda):

    npm install chart.js@4
    copy node_modules\chart.js\dist\chart.umd.js static\vendor\chartjs\chart.umd.min.js
    # Linux/macOS: cp node_modules/chart.js/dist/chart.umd.js static/vendor/chartjs/chart.umd.min.js

Fayl bo'lmasa sahifa baribir ishlaydi: `static/js/reports.js` diagrammalar o'rniga oddiy ustunlar chizadi.
