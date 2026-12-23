using 'main.bicep'

param monthlyBudget = 5
param budgetStartDate = '2026-12-01'

// Set by the deploy workflow: the image it built, a repository secret, and a repository variable.
param image = readEnvironmentVariable('IMAGE')
param databasePassword = readEnvironmentVariable('DATABASE_PASSWORD')
param alertEmail = readEnvironmentVariable('ALERT_EMAIL')
