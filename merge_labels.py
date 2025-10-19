import pandas as pd

# Read both CSV files
labels_azmain = pd.read_csv('labels_azmain.csv')
labels = pd.read_csv('labels.csv')

# Take first 709 entries from labels_azmain
azmain_first_709 = labels_azmain.iloc[:709]

# Get the IDs from the first 709 entries
azmain_ids = set(azmain_first_709['id'].values)

# Get entries from labels.csv that are NOT in the first 709 of azmain
labels_remaining = labels[~labels['id'].isin(azmain_ids)]

# Merge: first 709 from azmain + remaining from labels
merged = pd.concat([azmain_first_709, labels_remaining], ignore_index=False)

# Sort by ID to maintain order
merged = merged.sort_values('id').reset_index(drop=True)

# Save to new CSV
merged.to_csv('labels_merged.csv', index=False)

print(f"Merged CSV created successfully!")
print(f"Total entries: {len(merged)}")
print(f"From azmain (first 709): {len(azmain_first_709)}")
print(f"From labels (remaining): {len(labels_remaining)}")