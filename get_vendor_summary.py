import pandas as pd
import sqlite3
import logging 
from ingestion import ingest_db

logging.basicConfig(
    filename="logs/ingestion_db.log",
    level=logging.DEBUG,
    format='%(asctime)s - %(levelname)s - %(message)s',
    filemode='a'
)

def get_vendor_summary(connection):
    vendor_summary = pd.read_sql_query(
    """WITH freight_summary AS (
    SELECT
    VendorNumber,
    SUM(Freight) as TotalFreight
    FROM vendor_invoice
    GROUP BY VendorNumber), 

purchase_summary AS (
SELECT
p.VendorNumber,
p.VendorName,
p.Brand,
p.PurchasePrice,
SUM(p.Quantity) as TotalPurchaseQuantity,
SUM(p.Dollars) as TotalPurchaseDollars,
pp.Price as ActualPrice,
pp.Volume
FROM purchases p
JOIN purchase_prices as pp
ON p.Brand = pp.Brand
WHERE p.PurchasePrice > 0
GROUP BY p.Brand, p.VendorNumber, p.VendorName, p.PurchasePrice, pp.Price, pp.Volume
),

sales_summary AS (
    SELECT
    VendorNo,
    Brand,
    SUM(SalesDollars) as TotalSalesDollars,
    SUM(SalesQuantity) as TotalSalesQuantity,
    SUM(SalesPrice) as TotalSalesPrice,
    SUM(ExciseTax) as TotalExciseTax
    FROM sales
    GROUP BY VendorNo, Brand
)
SELECT
ps.VendorNumber,
ps.VendorName,
ps.Brand,
ps.PurchasePrice,
ps.TotalPurchaseQuantity,
ps.TotalPurchaseDollars,
ps.ActualPrice,
ps.Volume,
fs.TotalFreight,
ss.TotalSalesDollars,
ss.TotalSalesQuantity,
ss.TotalSalesPrice,
ss.TotalExciseTax
FROM purchase_summary ps
LEFT JOIN freight_summary fs ON ps.VendorNumber = fs.VendorNumber
LEFT JOIN sales_summary ss ON ps.VendorNumber = ss.VendorNo AND ps.Brand = ss.Brand
ORDER BY ps.TotalPurchaseDollars DESC""", connection)
    return vendor_summary

def clean_data(vendor_summary):
    vendor_summary['VendorName'] = vendor_summary['VendorName'].str.strip()
    vendor_summary['Volume'] = vendor_summary['Volume'].astype('float')
    vendor_summary.fillna(0, inplace=True)
    vendor_summary['GrossProfit'] = vendor_summary['TotalSalesDollars'] - vendor_summary['TotalPurchaseDollars']
    vendor_summary['ProfitMargin'] = (vendor_summary['GrossProfit'] / vendor_summary['TotalSalesDollars']) * 100
    #vòng quay hàng tồn kho, > 1 thì có thể là tồn kho trc đó, còn = 1 thì mua bn bán bấy nhiêu
    vendor_summary['StockTurnover'] = vendor_summary['TotalSalesQuantity'] / vendor_summary['TotalPurchaseQuantity']
    vendor_summary['SalesToPurchaseRatio'] = vendor_summary['TotalSalesDollars'] / vendor_summary['TotalPurchaseDollars']
    return vendor_summary

if __name__ == "__main__":
    conn = sqlite3.connect('inventory.db')
    logging.info("Creating Vendor Summary Table")
    vendor_summary = get_vendor_summary(conn)
    logging.info(vendor_summary.head())
    logging.info("Cleaning Vendor Summary Table")
    vendor_summary = clean_data(vendor_summary)
    logging.info(vendor_summary.head())
    logging.info("Saving Vendor Summary Table to Database")
    ingest_db(vendor_summary, 'vendor_summary', conn)
    logging.info("Vendor Summary Table Created Successfully")