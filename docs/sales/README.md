# Video Stacker sales sheet

`VideoStacker-Sales-Sheet.pdf` is a six-page landscape brochure in the same Warm Butter design as the VideoTrimmer, WBFonts, WBMail, WBTunes and WBDAW sales sheets: the `#0D0F13` base with a soft warm backdrop, a Butter `#F5C451` accent, framed screenshots, butter-edged ribbons and the Video Stacker icon in each page header. The text is selectable and the fonts are embedded. Page 1 introduces the product. Pages 2-5 cover Stack, Stitch, Create and Look. Page 6 summarizes the features and links to the latest release.

Rebuild on Windows with `python docs/sales/build_sales_sheet.py` (ReportLab, Pillow and PyMuPDF; Segoe UI fonts). The script also renders every page into `preview/` for checking.

## The screenshots

The sheet uses the screenshots in `docs/screenshots/` (the README shows `stack`, `stitch` and `light`). They show frames from [*Tears of Steel*](https://mango.blender.org/), (CC) Blender Foundation | mango.blender.org, licensed under [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/); the credit appears on the cover and the last page.

The current app was rendered on a hidden desktop at 1280 × 800 with 150% scaling. The demo uses the supplied preview frames from a wide shot and a cropped vertical shot. The progress and completion screens show staged UI states. The completed view uses Sky and the others use Butter. The image named `settings.png` shows Preferences.
