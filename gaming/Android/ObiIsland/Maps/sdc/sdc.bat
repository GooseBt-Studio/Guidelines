set DPI=900
for /f "delims=" %%f in ('dir /b /a-d *.gv 2^>nul') do dot -Tsvg "%%f" -o "%%~nf.svg"
for /f "delims=" %%f in ('dir /b /a-d *.gv 2^>nul') do dot -Tpdf "%%f" -o "%%~nf.pdf"
for /f "delims=" %%f in ('dir /b /a-d *.gv 2^>nul') do dot -Tpng -Gdpi=%DPI% "%%f" -o "%%~nf.png"