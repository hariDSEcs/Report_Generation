$r = Invoke-WebRequest -UseBasicParsing -Uri 'http://127.0.0.1:8000/health'
Write-Host $r.Content

