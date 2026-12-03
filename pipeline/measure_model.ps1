# Measure every open Power BI Desktop model: VertiPaq size, rows, columns, relationships and DAX query timings.
# Usage: measure_model.ps1 <out.json>
param([string]$Out)
Add-Type -Path "C:\Program Files\Microsoft Power BI Desktop\bin\Microsoft.PowerBI.AdomdClient.dll"
$root = "$env:LOCALAPPDATA\Microsoft\Power BI Desktop\AnalysisServicesWorkspaces"
$results = @()
function Q($c, $q) { $cmd = $c.CreateCommand(); $cmd.CommandText = $q; $cmd.CommandTimeout = 600; $r = $cmd.ExecuteReader(); $rows = @()
  while ($r.Read()) { $o = @{}; for ($i = 0; $i -lt $r.FieldCount; $i++) { $o[$r.GetName($i)] = $r.GetValue($i) }; $rows += [pscustomobject]$o }; $r.Close(); ,$rows }
foreach ($f in Get-ChildItem $root -Recurse -Filter msmdsrv.port.txt) {
  $port = [IO.File]::ReadAllText($f.FullName, [Text.Encoding]::Unicode).Trim()
  try { $c = New-Object Microsoft.AnalysisServices.AdomdClient.AdomdConnection "Data Source=localhost:$port"; $c.Open() } catch { continue }
  $tc = Q $c "SELECT [Name] FROM `$SYSTEM.TMSCHEMA_TABLES"; if ($tc.Count -eq 0) { $c.Close(); continue }
  $db = (Q $c "SELECT [CATALOG_NAME] FROM `$SYSTEM.DBSCHEMA_CATALOGS")[0].CATALOG_NAME
  $seg = Q $c "SELECT [DIMENSION_NAME],[USED_SIZE] FROM `$SYSTEM.DISCOVER_STORAGE_TABLE_COLUMN_SEGMENTS"
  $dic = Q $c "SELECT [DIMENSION_NAME],[DICTIONARY_SIZE] FROM `$SYSTEM.DISCOVER_STORAGE_TABLE_COLUMNS WHERE COLUMN_TYPE='BASIC_DATA'"
  $tables = Q $c "SELECT [Name],[IsHidden] FROM `$SYSTEM.TMSCHEMA_TABLES"
  $cols = Q $c "SELECT [ID] FROM `$SYSTEM.TMSCHEMA_COLUMNS WHERE [Type]<>3"
  $rels = Q $c "SELECT [CrossFilteringBehavior],[FromCardinality],[ToCardinality],[IsActive] FROM `$SYSTEM.TMSCHEMA_RELATIONSHIPS"
  $meas = Q $c "SELECT [Name] FROM `$SYSTEM.TMSCHEMA_MEASURES"
  $bytes = ($seg | Measure-Object USED_SIZE -Sum).Sum + ($dic | Measure-Object DICTIONARY_SIZE -Sum).Sum
  $byTable = @{}
  foreach ($s in $seg) { $byTable[$s.DIMENSION_NAME] += [double]$s.USED_SIZE }
  foreach ($d in $dic) { $byTable[$d.DIMENSION_NAME] += [double]$d.DICTIONARY_SIZE }
  # cold-cache timings: clear cache then run each query 3x and keep the median
  $clear = "<ClearCache xmlns='http://schemas.microsoft.com/analysisservices/2003/engine'><Object><DatabaseID>$db</DatabaseID></Object></ClearCache>"
  $isBefore = ($tables.Name -contains "orders") -and ($tables.Name -contains "geolocation")
  $o = if ($isBefore) { "olist_orders_dataset" } else { "fact_orders" }
  $queries = [ordered]@{
    "Q1 KPI cards"          = "EVALUATE ROW(""GMV"",[GMV],""Orders"",[Orders],""Late"",[Late Rate %],""Review"",[Avg Review])"
    "Q2 Region x month"     = "EVALUATE SUMMARIZECOLUMNS(dim_customer[customer_region], dim_date[year_month], ""GMV"",[GMV],""Late"",[Late Rate %])"
    "Q3 Seller league"      = "EVALUATE TOPN(50, SUMMARIZECOLUMNS(dim_seller[seller_key], ""GMV"",[GMV],""Review"",[Avg Review]), [GMV], DESC)"
    "Q4 Category late/bad"  = "EVALUATE SUMMARIZECOLUMNS(dim_product[category], ""Late"",[Late Rate %],""Bad"",[Bad Review %])"
  }
  if ($isBefore) {
    $queries = [ordered]@{
      "Q1 KPI cards"         = "EVALUATE ROW(""GMV"",[GMV],""Orders"",[Orders],""Late"",[Late Rate %],""Review"",[Avg Review])"
      "Q2 Region x month"    = "EVALUATE SUMMARIZECOLUMNS(customers[customer_state], orders[order_status], ""GMV"",[GMV],""Late"",[Late Rate %])"
      "Q3 Seller league"     = "EVALUATE TOPN(50, SUMMARIZECOLUMNS(sellers[seller_id], ""GMV"",[GMV],""Review"",[Avg Review]), [GMV], DESC)"
      "Q4 Category late/bad" = "EVALUATE SUMMARIZECOLUMNS(products[product_category_name], ""Late"",[Late Rate %],""LateRev"",[Avg Review Late])"
    }
  }
  $timings = [ordered]@{}
  foreach ($k in $queries.Keys) {
    $ms = @()
    for ($i = 0; $i -lt 3; $i++) {
      $x = $c.CreateCommand(); $x.CommandText = $clear; try { [void]$x.ExecuteNonQuery() } catch {}
      $sw = [Diagnostics.Stopwatch]::StartNew()
      try { $null = Q $c $queries[$k]; $sw.Stop(); $ms += $sw.Elapsed.TotalMilliseconds } catch { $ms += -1; Write-Host "$k failed: $($_.Exception.Message)" }
    }
    $timings[$k] = ($ms | Sort-Object)[1]
  }
  $results += [pscustomobject]@{ port = $port; model = $(if ($isBefore) { "before" } else { "after" }); size_mb = [math]::Round($bytes / 1MB, 2)
    tables = $tables.Count; visible_tables = ($tables | ? { -not $_.IsHidden }).Count; columns = $cols.Count; measures = $meas.Count
    relationships = $rels.Count; bidirectional = ($rels | ? { $_.CrossFilteringBehavior -eq 2 }).Count; many_to_many = ($rels | ? { $_.FromCardinality -eq 2 -and $_.ToCardinality -eq 2 }).Count
    table_mb = ($byTable.GetEnumerator() | Sort-Object Value -Descending | % { [pscustomobject]@{ table = $_.Key; mb = [math]::Round($_.Value / 1MB, 2) } })
    query_ms = $timings }
  $c.Close()
}
$results | ConvertTo-Json -Depth 5 | Set-Content -Encoding utf8 $Out
$results | % { "$($_.model) port=$($_.port) size=$($_.size_mb)MB tables=$($_.tables) cols=$($_.columns) rels=$($_.relationships) bidi=$($_.bidirectional)"; $_.query_ms | Out-String }
