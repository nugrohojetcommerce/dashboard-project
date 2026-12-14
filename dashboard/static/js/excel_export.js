/**
 * Jetcommerce BI — Clean Typed Excel (.xlsx) Export Utility
 * Ensures every numeric cell is written as a true Excel numeric value with
 * locale-independent Excel number formats (never mangled strings like "1056.25.625"),
 * and text/SKU codes remain pure text (no scientific notation).
 */
(function () {
  'use strict';

  const XLSX_CDN = 'https://cdn.jsdelivr.net/npm/xlsx@0.18.5/dist/xlsx.full.min.js';
  let xlsxPromise = null;

  function ensureXlsx() {
    if (typeof window.XLSX !== 'undefined') return Promise.resolve(window.XLSX);
    if (xlsxPromise) return xlsxPromise;
    xlsxPromise = new Promise((resolve, reject) => {
      const s = document.createElement('script');
      s.src = XLSX_CDN;
      s.onload = () => (window.XLSX ? resolve(window.XLSX) : reject(new Error('XLSX failed to initialize')));
      s.onerror = () => reject(new Error('Failed to load Excel export library'));
      document.head.appendChild(s);
    });
    return xlsxPromise;
  }

  /**
   * Robustly converts a raw number or formatted numeric string into a clean JS Number.
   * Handles both Indonesian ("1.234.567,89") and US ("1,234,567.89") strings safely.
   */
  function toSafeNumber(val) {
    if (val === null || val === undefined || val === '') return null;
    if (typeof val === 'number') return Number.isFinite(val) ? val : null;

    let s = String(val).trim();
    if (!s || s === '-' || s === '—' || s === 'N/A') return null;

    // Strip currency prefix, percent, spaces, non-breaking spaces
    s = s.replace(/rp\.?/gi, '').replace(/idr/gi, '').replace(/%/g, '').replace(/\s+/g, '');

    const hasDot = s.includes('.');
    const hasComma = s.includes(',');

    if (hasDot && hasComma) {
      // Whichever appears last is the decimal separator
      if (s.lastIndexOf(',') > s.lastIndexOf('.')) {
        s = s.replace(/\./g, '').replace(',', '.');
      } else {
        s = s.replace(/,/g, '');
      }
    } else if (hasDot) {
      const dotCount = (s.match(/\./g) || []).length;
      if (dotCount > 1) {
        // Multiple dots -> thousands separators (e.g. "1.234.567")
        s = s.replace(/\./g, '');
      }
      // Single dot -> standard JS decimal (e.g. "1056.25")
    } else if (hasComma) {
      const commaCount = (s.match(/,/g) || []).length;
      if (commaCount > 1) {
        s = s.replace(/,/g, '');
      } else {
        const parts = s.split(',');
        // "12,34" -> decimal; "1,234" -> thousands
        s = parts[1].length === 3 ? parts.join('') : parts.join('.');
      }
    }

    const n = Number(s);
    return Number.isFinite(n) ? n : null;
  }

  function sanitizeSheetName(name) {
    const clean = String(name || 'Report').replace(/[\\/?*[\]:]/g, ' ').trim();
    return (clean || 'Report').slice(0, 31);
  }

  function buildTypedWorksheet(XLSX, columns, rows) {
    const aoa = [columns.map(c => c.header)];
    const colWidths = columns.map(c => Math.max(10, String(c.header || '').length + 3));

    rows.forEach((row, rIdx) => {
      const outRow = columns.map((col, cIdx) => {
        const raw = typeof col.value === 'function'
          ? col.value(row, rIdx)
          : (Array.isArray(row) ? row[cIdx] : row[col.key]);

        const t = col.type || 'auto';
        if (t === 'text') {
          const txt = raw === null || raw === undefined ? '' : String(raw);
          colWidths[cIdx] = Math.min(48, Math.max(colWidths[cIdx], txt.length + 2));
          return txt;
        }

        if (t === 'int' || t === 'currency' || t === 'dec1' || t === 'dec2' || t === 'pct' || t === 'pct1' || t === 'pct_ratio') {
          const n = toSafeNumber(raw);
          if (n === null) return '';
          let numVal = n;
          if (t === 'int' || t === 'currency') numVal = Math.round(n);
          else if (t === 'dec1') numVal = Math.round(n * 10) / 10;
          else if (t === 'dec2') numVal = Math.round(n * 100) / 100;
          else if (t === 'pct') numVal = Math.round(n * 100) / 10000;
          else if (t === 'pct1') numVal = Math.round(n * 10) / 1000;
          else if (t === 'pct_ratio') numVal = Math.round(n * 10000) / 10000;

          const approxLen = String(Math.round(Math.abs(n))).length + (t === 'currency' || t === 'int' ? 5 : 7);
          colWidths[cIdx] = Math.min(48, Math.max(colWidths[cIdx], approxLen));
          return numVal;
        }

        // auto
        if (typeof raw === 'number' && Number.isFinite(raw)) {
          colWidths[cIdx] = Math.min(48, Math.max(colWidths[cIdx], String(raw).length + 4));
          return raw;
        }
        const txt = raw === null || raw === undefined ? '' : String(raw);
        colWidths[cIdx] = Math.min(48, Math.max(colWidths[cIdx], txt.length + 2));
        return txt;
      });
      aoa.push(outRow);
    });

    const ws = XLSX.utils.aoa_to_sheet(aoa);

    // Apply explicit Excel cell types & plain numeric formats (no thousands separator)
    // so numbers stay pure numeric values without locale dot/comma confusion across Excel setups.
    const fmtMap = {
      int: '0',
      currency: '0',
      dec1: '0.0',
      dec2: '0.00',
      pct: '0.00%',
      pct1: '0.0%',
      pct_ratio: '0.00%',
    };

    for (let r = 1; r <= rows.length; r++) {
      for (let c = 0; c < columns.length; c++) {
        const addr = XLSX.utils.encode_cell({ r, c });
        const cell = ws[addr];
        if (!cell) continue;
        const col = columns[c];
        const t = col.type || 'auto';

        if (t === 'text') {
          cell.t = 's';
          cell.z = '@';
        } else if (cell.t === 'n') {
          cell.z = col.numFmt || fmtMap[t] || (Number.isInteger(cell.v) ? '0' : '0.00');
        }
      }
    }

    ws['!cols'] = colWidths.map(wch => ({ wch }));
    return ws;
  }

  /**
   * Download an Excel (.xlsx) workbook.
   * Accepts either:
   *   { filename, sheetName, columns, rows }
   * or multi-sheet:
   *   { filename, sheets: [{ name, columns, rows }] }
   */
  async function download(opts) {
    try {
      const XLSX = await ensureXlsx();
      const wb = XLSX.utils.book_new();
      const sheets = Array.isArray(opts.sheets) && opts.sheets.length
        ? opts.sheets
        : [{ name: opts.sheetName || 'Data', columns: opts.columns || [], rows: opts.rows || [] }];

      sheets.forEach((sh) => {
        const ws = buildTypedWorksheet(XLSX, sh.columns || [], sh.rows || []);
        XLSX.utils.book_append_sheet(wb, ws, sanitizeSheetName(sh.name));
      });

      let fname = String(opts.filename || 'export.xlsx').trim();
      if (!fname.toLowerCase().endsWith('.xlsx')) {
        fname = fname.replace(/\.csv$/i, '') + '.xlsx';
      }
      XLSX.writeFile(wb, fname);
      return true;
    } catch (err) {
      console.error('Excel export failed:', err);
      if (window.BIToast) {
        window.BIToast('Failed to export Excel file: ' + (err.message || err), 'error');
      }
      return false;
    }
  }

  window.JCExcelExport = {
    download,
    toSafeNumber,
  };
})();
