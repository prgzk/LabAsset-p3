
import labasset as app

app.SAVING = True
for table in app.TABLES:
    table.rows = []
    table.save()

app.labs.add("L01", "AI Lab", "Tech Block", "2", "Dr. Rao", "40")
app.labs.add("L02", "Electronics Lab", "Main Block", "1", "Dr. Iyer", "30")

app.equipment.add("E01", "Workstation", "Computer", "Dell", "T5820",
                  "2025-01-10", "3", "Working", "L01", "Rack A",
                  "2027-07-01", "2027-01-05")
app.equipment.add("E02", "Oscilloscope", "Instrument", "Tektronix", "TBS1052",
                  "2025-03-15", "1", "Working", "L02", "Bench 3",
                  "2027-01-01", "2027-10-01")

app.users.add("PES001", "Asha", "CSE", "Student", "asha@example.com",
              "9000000001")
app.users.add("FAC001", "Meera", "CSE", "Faculty", "meera@example.com",
              "9000000002")

# one returned late, one still not returned
app.bookings.add("B1", "PES001", "E01", "L01", "2026-12-15", "09:00", "12:00",
                 "Project", "Returned")
app.transactions.add("T1", "B1", "2026-12-15 09:00", "2026-12-16 10:00", "Good")
app.bookings.add("B2", "PES001", "E02", "L02", "2026-12-20", "14:00", "16:00",
                 "Testing", "Issued")
app.transactions.add("T2", "B2", "2026-12-20 14:00", "", "")

app.maintenance.add("M1", "E01", "Fan noise", "2026-12-01", "Kumar",
                    "Resolved", "2026-12-04")
print("Sample data created. Now run labasset.py")
