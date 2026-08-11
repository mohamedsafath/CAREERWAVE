import sqlite3

db = '/Users/apple/Desktop/CAREERWAVE/CAREERWAVEE/CW/api/careerwave.db'
conn = sqlite3.connect(db)

# Delete the 6 QA test users with XSS payloads in full_name
# These are purely test artifacts (emails starting with qa_)
rows = conn.execute("""
    SELECT u.id, u.email, p.full_name
    FROM users u
    LEFT JOIN profiles p ON p.user_id = u.id
    WHERE p.full_name LIKE '%alert%' AND u.email LIKE 'qa_%'
""").fetchall()

print(f"Found {len(rows)} QA test users to remove:")
for r in rows:
    print(f"  id={r[0]}, email={r[1]}, full_name={repr(r[2])}")

if rows:
    ids = [r[0] for r in rows]
    conn.execute(f"DELETE FROM profiles WHERE user_id IN ({','.join('?'*len(ids))})", ids)
    conn.execute(f"DELETE FROM users WHERE id IN ({','.join('?'*len(ids))})", ids)
    conn.commit()
    print(f"Deleted {len(ids)} test users.")
else:
    print("Nothing to delete.")

conn.close()
print("Done.")
