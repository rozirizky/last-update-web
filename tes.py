from datetime import datetime

def check_date_diff(date1, date2):
    fmt = "%Y-%m-%d %H:%M:%S"
    dt1 = datetime.strptime(date1, fmt)
    dt2 = datetime.strptime(date2, fmt)
    
    diff = dt2 - dt1
    total_days = abs(diff.total_seconds()) / (24 * 3600)  # selisih dalam hari
    
    print("Selisih:", diff)
    
    if total_days <= 2:
        print("Success")
    else:
        print("Selisih lebih dari 2 hari")

# Contoh pemakaian
check_date_diff("2025-07-10 19:11:51", "2025-07-12 18:00:00")  # Success
check_date_diff("2025-07-10 19:11:51", "2025-07-14 00:00:00")  # Selisih lebih dari 2 hari
check_date_diff("2025-07-13 19:11:51", "2025-07-12 00:00:00")  # Selisih lebih dari 2 hari
