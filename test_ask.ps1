$body = @{
    question = "How many customers"
} | ConvertTo-Json

$response = Invoke-WebRequest -Uri "http://127.0.0.1:8000/ask" -Method POST -ContentType "application/json" -Body $body -UseBasicParsing

Write-Host "Status Code: $($response.StatusCode)"
Write-Host "Content: $($response.Content)"

