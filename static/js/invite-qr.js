/**
 * Draws a QR code on a canvas. Used for the Leader's invite link.
 * Needs static/js/vendor/qrcode-generator.js (global `qrcode`) loaded before this module is used.
 */

// Blank border around the code. Phone cameras need 4 modules to find the code reliably.
const QUIET_ZONE_MODULES = 4;
// "H" recovers about 30% damage. The logo in the middle covers under 5% of the code, so it still scans from a screen or a print.
const ERROR_CORRECTION_LEVEL = 'H';
// Share of the code's width that the logo takes, and the white margin around it in modules.
const LOGO_WIDTH_SHARE = 0.34;
const LOGO_MARGIN_MODULES = 1;

export const isQrLibraryLoaded = () => typeof window.qrcode === 'function';

const isImageReady = image => Boolean(image && image.complete && image.naturalWidth);

/** Puts the logo on a white box in the middle of the code. The box edges sit on module edges so no module is cut in half. */
function drawLogoInTheMiddle(drawing, canvasSize, moduleSize, moduleCount, logoImage){
    const logoWidthInModules = Math.round(moduleCount * LOGO_WIDTH_SHARE);
    const logoHeightInModules = Math.max(1, Math.ceil(logoWidthInModules * logoImage.naturalHeight / logoImage.naturalWidth));
    const boxWidth = (logoWidthInModules + 2 * LOGO_MARGIN_MODULES) * moduleSize;
    const boxHeight = (logoHeightInModules + 2 * LOGO_MARGIN_MODULES) * moduleSize;
    const boxLeft = Math.round((canvasSize - boxWidth) / 2 / moduleSize) * moduleSize;
    const boxTop = Math.round((canvasSize - boxHeight) / 2 / moduleSize) * moduleSize;
    drawing.fillStyle = '#ffffff';
    drawing.fillRect(boxLeft, boxTop, boxWidth, boxHeight);
    const logoWidth = logoWidthInModules * moduleSize;
    const logoHeight = logoWidth * logoImage.naturalHeight / logoImage.naturalWidth;
    drawing.drawImage(logoImage, boxLeft + (boxWidth - logoWidth) / 2, boxTop + (boxHeight - logoHeight) / 2, logoWidth, logoHeight);
}

/**
 * Draws `text` as a QR code. The canvas is resized to a whole number of pixels per module, at most `sizeInPixels` wide.
 * `logoImage` is optional: a loaded <img>. Without it the plain code is drawn.
 */
export function drawQrCode(canvas, text, sizeInPixels, logoImage = null){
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
    if (isImageReady(logoImage)) drawLogoInTheMiddle(drawing, canvas.width, moduleSize, moduleCount, logoImage);
}
