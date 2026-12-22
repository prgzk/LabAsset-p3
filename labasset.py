
import csv
import json

TODAY = "2026-12-22"      # asked again when the program starts
SAVING = False            # main() turns this on; tests leave it off
HOURS_PER_DAY = 8         # operating hours of a lab
PERIOD_DAYS = 30          # utilization is measured over one month


class Table:
    """One kind of record. Each record is a dictionary; field 1 is its ID."""

    def __init__(self, filename, fields):
        self.filename = filename
        self.fields = fields
        self.rows = []

    def find(self, key):
        for row in self.rows:
            if row[self.fields[0]] == key.upper():
                return row
        raise ValueError("ID not found: " + key)

    def add(self, *values):
        row = dict(zip(self.fields, values))
        self.rows.append(row)
        self.save()
        return row

    def new_id(self, letter):
        return letter + str(len(self.rows) + 1)

    def load(self):
        try:
            with open(self.filename, newline="") as file:
                if self.filename.endswith(".csv"):
                    self.rows = list(csv.DictReader(file))
                else:
                    self.rows = json.load(file)
        except FileNotFoundError:
            self.rows = []

    def save(self):
        if not SAVING:
            return
        with open(self.filename, "w", newline="") as file:
            if self.filename.endswith(".csv"):
                writer = csv.DictWriter(file, self.fields)
                writer.writeheader()
                writer.writerows(self.rows)
            else:
                json.dump(self.rows, file, indent=4)


labs = Table("labs.csv",
             ["lab_id", "name", "building", "floor", "incharge", "capacity"])
equipment = Table("equipment.csv",
                  ["equipment_id", "name", "category", "brand", "model",
                   "purchase_date", "quantity", "status", "lab_id", "location",
                   "calibration_date", "warranty_date"])
users = Table("users.csv",
              ["user_id", "name", "department", "role", "email", "contact"])
bookings = Table("bookings.json",
                 ["booking_id", "user_id", "equipment_id", "lab_id", "date",
                  "start", "end", "purpose", "status"])
transactions = Table("transactions.json",
                     ["transaction_id", "booking_id", "issue_time",
                      "return_time", "condition"])
maintenance = Table("maintenance.json",
                    ["request_id", "equipment_id", "fault", "reported_date",
                     "technician", "status", "resolved_date"])
TABLES = [labs, equipment, users, bookings, transactions, maintenance]


def require(condition, message):
    """Stop with an error message if a rule is broken."""
    if not condition:
        raise ValueError(message)


# Dates are "YYYY-MM-DD" and times "HH:MM", so < and > compare them correctly.
def day_number(date):
    """Turn a date into a count of days, so two dates can be subtracted."""
    parts = date.split("-")
    require(len(parts) == 3 and len(date) == 10, "Date must be YYYY-MM-DD")
    year, month, day = int(parts[0]), int(parts[1]), int(parts[2])
    months = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
    if year % 4 == 0 and (year % 100 != 0 or year % 400 == 0):
        months[1] = 29
    require(1 <= month <= 12 and 1 <= day <= months[month - 1], "Invalid date")
    past = year - 1
    leap_days = past // 4 - past // 100 + past // 400
    return past * 365 + leap_days + sum(months[:month - 1]) + day


def minutes(time):
    parts = time.split(":")
    require(len(parts) == 2 and len(time) == 5, "Time must be HH:MM")
    require(int(parts[0]) < 24 and int(parts[1]) < 60, "Invalid time")
    return int(parts[0]) * 60 + int(parts[1])


def hours(booking):
    return (minutes(booking["end"]) - minutes(booking["start"])) / 60


# =========================================================================
# PART A : LABORATORY, EQUIPMENT AND USER MANAGEMENT
# =========================================================================
def check(field, value):
    require(value != "", field + " cannot be empty")
    if field.endswith("_date"):
        day_number(value)
    if field == "quantity":
        require(value.isdigit() and int(value) > 0, "Quantity must be 1 or more")
    if field == "status":
        require(value in ["Working", "Under Maintenance", "Retired"],
                "Status: Working / Under Maintenance / Retired")
    if field == "lab_id":
        labs.find(value)


def add_record(table):
    values = []
    for field in table.fields:
        value = input(field + ": ").strip()
        if field.endswith("_id"):
            value = value.upper()
        if field == table.fields[0]:       # a new ID only has to be filled in
            require(value != "", field + " cannot be empty")
        else:
            check(field, value)
        values.append(value)
    for row in table.rows:
        require(row[table.fields[0]] != values[0], "ID already exists")
    table.add(*values)


def update_record(table):
    row = table.find(input("ID: "))
    for field in table.fields[1:]:
        value = input(field + " [" + row[field] + "] (Enter = keep): ").strip()
        if value:
            check(field, value)
            row[field] = value
    table.save()


def delete_record(table):
    row = table.find(input("ID: "))
    field = table.fields[0]
    for other in [equipment, bookings, maintenance]:
        if other != table:
            for record in other.rows:
                require(record.get(field) != row[field],
                        "Cannot delete: it is used in " + other.filename)
    table.rows.remove(row)
    table.save()


def show(rows):
    for row in rows:
        print(" | ".join(row.values()))
    if not rows:
        print("No records")


def search(table):
    word = input("Search for: ").lower()
    show(list(filter(lambda row: word in str(row).lower(), table.rows)))


def manage(table):
    choice = input("1.Add 2.Display 3.Search 4.Update 5.Delete : ")
    if choice == "1":
        add_record(table)
    elif choice == "2":
        show(table.rows)
    elif choice == "3":
        search(table)
    elif choice == "4":
        update_record(table)
    elif choice == "5":
        delete_record(table)


# =========================================================================
# PART B : BOOKING, ISSUE / RETURN AND MAINTENANCE
# =========================================================================
def units_free(equipment_id, date, start, end):
    """Check every minute of the slot and count who else has the equipment."""
    item = equipment.find(equipment_id)
    if item["status"] != "Working":
        return 0
    most = 0
    for minute in range(minutes(start), minutes(end)):
        count = 0
        for b in bookings.rows:
            if (b["equipment_id"] == item["equipment_id"] and b["date"] == date
                    and b["status"] in ["Requested", "Approved", "Issued"]
                    and minutes(b["start"]) <= minute < minutes(b["end"])):
                count += 1
        most = max(most, count)
    return max(int(item["quantity"]) - most, 0)


def book(user_id, equipment_id, date, start, end, purpose):
    user = users.find(user_id)
    item = equipment.find(equipment_id)
    day_number(date)
    require(date >= TODAY, "Date is in the past")
    require(minutes(start) < minutes(end), "End must be after start")
    require(units_free(equipment_id, date, start, end) > 0,
            "Equipment is not available")
    return bookings.add(bookings.new_id("B"), user["user_id"],
                        item["equipment_id"], item["lab_id"], date, start, end,
                        purpose, "Requested")


def change_status(booking_id, old, new):
    booking = bookings.find(booking_id)
    require(booking["status"] in old, "Booking is " + booking["status"])
    booking["status"] = new
    bookings.save()
    return booking


def issued_count(equipment_id):
    return len([b for b in bookings.rows
                if b["equipment_id"] == equipment_id
                and b["status"] == "Issued"])


def issue(booking_id, time):
    booking = bookings.find(booking_id)
    item = equipment.find(booking["equipment_id"])
    minutes(time)
    require(booking["date"] == TODAY, "Booking is not for today")
    require(item["status"] == "Working", "Equipment is " + item["status"])
    require(issued_count(item["equipment_id"]) < int(item["quantity"]),
            "All units are already issued")
    change_status(booking_id, ["Approved"], "Issued")
    return transactions.add(transactions.new_id("T"), booking["booking_id"],
                            TODAY + " " + time, "", "")


def give_back(transaction_id, time, condition):
    record = transactions.find(transaction_id)
    require(record["return_time"] == "", "Already returned")
    require(condition in ["Good", "Damaged"], "Enter Good or Damaged")
    minutes(time)
    require(TODAY + " " + time >= record["issue_time"], "Return is before issue")
    record["return_time"] = TODAY + " " + time
    record["condition"] = condition
    transactions.save()
    booking = change_status(record["booking_id"], ["Issued"], "Returned")
    if condition == "Damaged":
        report_fault(booking["equipment_id"], "Returned damaged", "Unassigned")
    return record


def report_fault(equipment_id, fault, technician):
    item = equipment.find(equipment_id)
    if item["status"] == "Retired":
        return None                     # retired items are not repaired
    item["status"] = "Under Maintenance"
    equipment.save()
    return maintenance.add(maintenance.new_id("M"), item["equipment_id"],
                           fault, TODAY, technician, "Open", "")


def resolve(request_id):
    request = maintenance.find(request_id)
    require(request["status"] == "Open", "Already resolved")
    request["status"] = "Resolved"
    request["resolved_date"] = TODAY
    maintenance.save()
    still_open = [m for m in maintenance.rows if m["status"] == "Open"
                  and m["equipment_id"] == request["equipment_id"]]
    if not still_open:
        equipment.find(request["equipment_id"])["status"] = "Working"
        equipment.save()


def slip(title, table, row):
    """Print a confirmation or receipt and keep a copy in receipts.txt."""
    lines = ["----- " + title + " -----"]
    for field in table.fields:
        lines.append(field + ": " + row[field])
    text = "\n".join(lines)
    print(text)
    if SAVING:
        with open("receipts.txt", "a") as file:
            print(text, file=file)


def booking_menu():
    print("1.Book 2.Approve 3.Cancel 4.Issue 5.Return 6.Check availability")
    print("7.Show bookings 8.Show transactions 9.New fault 10.Resolve fault")
    choice = input("Choice: ")
    if choice == "1":
        row = book(input("User ID: "), input("Equipment ID: "),
                   input("Date: "), input("Start: "), input("End: "),
                   input("Purpose: "))
        slip("BOOKING CONFIRMATION", bookings, row)
    elif choice == "2":
        change_status(input("Booking ID: "), ["Requested"], "Approved")
    elif choice == "3":
        change_status(input("Booking ID: "), ["Requested", "Approved"],
                      "Cancelled")
    elif choice == "4":
        row = issue(input("Booking ID: "), input("Issue time: "))
        slip("ISSUE RECEIPT", transactions, row)
    elif choice == "5":
        row = give_back(input("Transaction ID: "), input("Return time: "),
                        input("Condition (Good/Damaged): "))
        slip("RETURN RECEIPT", transactions, row)
    elif choice == "6":
        print("Units free:", units_free(input("Equipment ID: "), input("Date: "),
                                        input("Start: "), input("End: ")))
    elif choice == "7":
        show(bookings.rows)
    elif choice == "8":
        show(transactions.rows)
    elif choice == "9":
        report_fault(input("Equipment ID: "), input("Fault: "),
                     input("Technician: "))
    elif choice == "10":
        resolve(input("Request ID: "))


# =========================================================================
# PART C : UTILIZATION AND MAINTENANCE ANALYTICS
# =========================================================================
def count(values):
    result = {}
    for value in values:
        result[value] = result.get(value, 0) + 1
    return result


def top_three(counts):
    return sorted(counts.items(), key=lambda pair: pair[1], reverse=True)[:3]


def utilization(field, value):
    """booked hours / available hours x 100, for items where field == value."""
    booked = 0
    available = 0
    for item in equipment.rows:
        if item[field] == value:
            available += HOURS_PER_DAY * PERIOD_DAYS * int(item["quantity"])
            for b in bookings.rows:
                age = day_number(TODAY) - day_number(b["date"])
                if (b["equipment_id"] == item["equipment_id"]
                        and b["status"] in ["Approved", "Issued", "Returned"]
                        and 0 <= age < PERIOD_DAYS):
                    booked += hours(b)
    return int(booked / available * 10000) / 100 if available else 0


def is_overdue(booking):
    due = booking["date"] + " " + booking["end"]
    if booking["status"] == "Issued":
        return booking["date"] < TODAY
    for t in transactions.rows:
        if t["booking_id"] == booking["booking_id"] and t["return_time"] > due:
            return True
    return False


def average(values):
    return int(sum(values) / len(values) * 100) / 100 if values else 0


def analytics():
    lines = ["===== ANALYTICS ====="]
    valid = [b for b in bookings.rows if b["status"] != "Cancelled"]
    lines.append("1. Top 3 booked: "
                 + str(top_three(count([b["equipment_id"] for b in valid]))))

    lines.append("2 and 8. Utilization % (last 30 days)")
    for field in ["equipment_id", "lab_id", "category"]:
        for value in sorted(set([e[field] for e in equipment.rows])):
            lines.append("   " + field + " " + value + " : "
                         + str(utilization(field, value)))

    faults = count([m["equipment_id"] for m in maintenance.rows])
    lines.append("3. Most maintenance requests: " + str(top_three(faults)[:1]))

    repair_days = [day_number(m["resolved_date"])
                   - day_number(m["reported_date"])
                   for m in maintenance.rows if m["status"] == "Resolved"]
    lines.append("4. Average booking hours: "
                 + str(average([hours(b) for b in valid])))
    lines.append("   Average repair days: " + str(average(repair_days)))

    late = list(filter(is_overdue, bookings.rows))
    lines.append("5. Overdue bookings: "
                 + str([b["booking_id"] for b in late]))
    late_users = count([b["user_id"] for b in late])
    lines.append("   Repeated overdue users: "
                 + str([u for u in late_users if late_users[u] > 1]))

    lines.append("6. Lab summary")
    for lab in labs.rows:
        total = 0
        free = 0
        for item in equipment.rows:
            if item["lab_id"] == lab["lab_id"]:
                total += int(item["quantity"])
                if item["status"] == "Working":
                    free += (int(item["quantity"])
                             - issued_count(item["equipment_id"]))
        lines.append("   " + lab["name"] + " : total " + str(total)
                     + ", available " + str(free))

    lines.append("7. Calibration / warranty due within 30 days")
    for item in equipment.rows:
        for field in ["calibration_date", "warranty_date"]:
            if day_number(item[field]) <= day_number(TODAY) + 30:
                lines.append("   " + item["name"] + " " + field + " "
                             + item[field])
    return lines


# =========================================================================
# PART D : REPORTS AND DATA MANAGEMENT
# (saving and loading CSV / JSON files is done by the Table class above)
# =========================================================================
def overall():
    total = 0
    available = 0
    for item in equipment.rows:
        total += int(item["quantity"])
        if item["status"] == "Working":
            available += (int(item["quantity"])
                          - issued_count(item["equipment_id"]))
    active = [b for b in bookings.rows
              if b["status"] in ["Requested", "Approved", "Issued"]]
    overdue = [b for b in bookings.rows
               if b["status"] == "Issued" and is_overdue(b)]
    open_requests = [m for m in maintenance.rows if m["status"] == "Open"]
    return ["===== OVERALL REPORT =====",
            "Total equipment     : " + str(total),
            "Available equipment : " + str(available),
            "Active bookings     : " + str(len(active)),
            "Overdue returns     : " + str(len(overdue)),
            "Open maintenance    : " + str(len(open_requests))]


def records(title, rows):
    return ["===== " + title + " ====="] + [" | ".join(r.values()) for r in rows]


def reports_menu():
    choice = input("1.Full report 2.User history 3.Equipment usage : ")
    if choice == "1":
        lines = (records("LABORATORIES", labs.rows)
                 + records("INVENTORY", equipment.rows)
                 + records("MAINTENANCE", maintenance.rows)
                 + analytics() + overall())
    elif choice == "2":
        key = users.find(input("User ID: "))["user_id"]
        lines = records("HISTORY OF " + key,
                        [b for b in bookings.rows if b["user_id"] == key])
    elif choice == "3":
        key = equipment.find(input("Equipment ID: "))["equipment_id"]
        lines = records("USAGE OF " + key,
                        [b for b in bookings.rows if b["equipment_id"] == key])
    else:
        return
    print("\n".join(lines))
    with open("report.txt", "w") as file:
        print("\n".join(lines), file=file)


# =========================================================================
# MAIN MENU
# =========================================================================
def main():
    global TODAY, SAVING
    SAVING = True
    for table in TABLES:
        table.load()
    date = input("Today's date (YYYY-MM-DD): ")
    day_number(date)
    TODAY = date

    while True:
        print("\n1.Labs 2.Equipment 3.Users 4.Booking and maintenance "
              "5.Reports 0.Exit")
        choice = input("Choice: ")
        try:
            if choice == "1":
                manage(labs)
            elif choice == "2":
                manage(equipment)
            elif choice == "3":
                manage(users)
            elif choice == "4":
                booking_menu()
            elif choice == "5":
                reports_menu()
            elif choice == "0":
                break
        except ValueError as error:
            print("Error:", error)


if __name__ == "__main__":
    main()
