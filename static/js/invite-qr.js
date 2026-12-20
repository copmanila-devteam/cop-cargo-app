/**
 * Draws a QR code on a canvas. Used for the Leader's invite link.
 * Needs static/js/vendor/qrcode-generator.js (global `qrcode`) loaded before this module is used.
 */

// Blank border around the code. Phone cameras need 4 modules to find the code reliably.
const QUIET_ZONE_MODULES = 4;
// "M" recovers about 15% damage: enough for a screen or a printed page, and keeps the code coarse and easy to scan.
const ERROR_CORRECTION_LEVEL = 'M';

export const isQrLibraryLoaded = () => typeof window.qrcode === 'function';

/** Draws `text` as a QR code. The canvas is resized to a whole number of pixels per module, at most `sizeInPixels` wide. */
export function drawQrCode(canvas, text, sizeInPixels){
    const code = window.qrcode(0, ERROR_CORRECTION_LEVEL); // 0 = smallest version that fits the text
    code.addData(text);
    code.make();
    const moduleCount = code.getModuleCount();
    const modulesAcross = moduleCount + 2 * QUIET_ZONE_MODULES;
    const moduleSize = Math.max(1, Math.floor(sizeInPixels / modulesAcross));
    canvas.width = moduleSize * modulesAcross;
    canvas.height = canvas.width;
    const drawing = canvas.getContext('2d');
    drawing.fillStyle = '#ffffff';
    drawing.fillRect(0, 0, canvas.width, canvas.height);
    drawing.fillStyle = '#000000';
    for (let row = 0; row < moduleCount; row++){
        for (let column = 0; column < moduleCount; column++){
            if (code.isDark(row, column)){
                drawing.fillRect((column + QUIET_ZONE_MODULES) * moduleSize, (row + QUIET_ZONE_MODULES) * moduleSize, moduleSize, moduleSize);
            }
        }
    }
}
