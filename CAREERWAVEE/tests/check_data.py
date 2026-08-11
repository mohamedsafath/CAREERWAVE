import pandas as pd

df = pd.read_csv('master_dataset_fixed.csv')
print('Dataset shape:', df.shape)
print('\nColumn names:')
print(df.columns.tolist())
print('\n--- Potential career columns ---')
for col in df.columns:
    if 'career' in col.lower() or 'job' in col.lower() or col == 'career_label':
        print(f'\n{col}:')
        print(df[col].value_counts(dropna=False).head(10))
