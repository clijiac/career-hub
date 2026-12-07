@echo off
REM resume workbench IIS setup - appcmd version (run elevated, idempotent)
REM dedicated site "study" bound to study.imlocal.com:80
setlocal
for %%I in ("%~dp0..\..\..") do set "REPO=%%~fI"
set "APPCMD=%windir%\system32\inetsrv\appcmd.exe"
set "LEARN=%REPO%\study-hub\site"
set "MATS=%REPO%\agent-learning\03-materials"
set "SRC=%REPO%\agent-learning"
set "JOBS=%REPO%\study-hub\deploy\iis"
set SITE=study
set HOST_=study.imlocal.com

REM 0. kill previous stuck powershell runs of setup-iis.ps1 (they may hold the IIS config lock)
wmic process where "name='powershell.exe' and CommandLine like '%%setup-iis.ps1%%'" call terminate >nul 2>&1

REM 1. remove vdirs previously mounted under Default Web Site (ignore errors)
%APPCMD% delete vdir /vdir.name:"Default Web Site/learn" 2>nul && echo removed /learn
%APPCMD% delete vdir /vdir.name:"Default Web Site/03-materials" 2>nul && echo removed /03-materials
%APPCMD% delete vdir /vdir.name:"Default Web Site/jobs" 2>nul && echo removed /jobs
if exist C:\inetpub\wwwroot\index.html.bak move /y C:\inetpub\wwwroot\index.html.bak C:\inetpub\wwwroot\index.html >nul
if exist C:\inetpub\wwwroot\index.html (del /q C:\inetpub\wwwroot\index.html && echo portal removed)

REM 2. site: add if missing, else fix root physical path
%APPCMD% add site /name:"%SITE%" /bindings:"http/*:80:%HOST_%" /physicalPath:"%LEARN%" 2>nul
if errorlevel 1 (
  %APPCMD% set vdir "%SITE%/" /physicalPath:"%LEARN%" >nul && echo site root updated
) else (
  echo site created
)
%APPCMD% set site "%SITE%" /bindings:"http/*:80:%HOST_%" >nul 2>&1
%APPCMD% start site "%SITE%" >nul 2>&1

REM 3. virtual dirs: add if missing, else update physicalPath
%APPCMD% add app /site.name:"%SITE%" /path:"/03-materials" /physicalPath:"%MATS%" 2>nul
%APPCMD% set app "%SITE%/03-materials" /applicationPool:"DefaultAppPool" >nul
%APPCMD% set vdir "%SITE%/03-materials/" /physicalPath:"%MATS%" >nul && echo /03-materials ready
%APPCMD% add app /site.name:"%SITE%" /path:"/jobs" /physicalPath:"%JOBS%" 2>nul
%APPCMD% set vdir "%SITE%/jobs/" /physicalPath:"%JOBS%" >nul && echo /jobs ready
%APPCMD% add app /site.name:"%SITE%" /path:"/src" /physicalPath:"%SRC%" 2>nul
%APPCMD% set vdir "%SITE%/src/" /physicalPath:"%SRC%" >nul && echo /src ready

REM 4. directory browsing on 03-materials and src (practice dirs, raw md)
%APPCMD% set config "%SITE%/03-materials" /section:system.webServer/directoryBrowse /enabled:true && echo dirBrowse mats
%APPCMD% set config "%SITE%/src" /section:system.webServer/directoryBrowse /enabled:true && echo dirBrowse src

REM 5. .md MIME types (add; duplicate-add just errors out, fine)
%APPCMD% set config "%SITE%" /section:system.webServer/staticContent /+"[fileExtension='.md',mimeType='text/markdown; charset=utf-8']" >nul && echo mime .md
%APPCMD% set config "%SITE%" /section:system.webServer/staticContent /+"[fileExtension='.markdown',mimeType='text/markdown; charset=utf-8']" >nul && echo mime .markdown

echo === done ===
