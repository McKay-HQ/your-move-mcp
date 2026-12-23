// Your Move on Azure: a Container App that scales to zero, a free-tier Azure DocumentDB cluster for games, capped logs and
// a monthly budget alert. Deployed into an existing resource group by .github/workflows/deploy.yml.

@description('Azure region for every resource.')
param location string = resourceGroup().location

@description('Container image to run, such as ghcr.io/mckay-hq/your-move-mcp:<commit>.')
param image string

@secure()
@minLength(16)
@description('Password for the database administrator. Letters and digits only, so it needs no escaping in the connection string.')
param databasePassword string

@description('Email address for the budget alert.')
param alertEmail string

@description('Monthly budget in US dollars. An email goes out at 80% of it, actual or forecast.')
param monthlyBudget int = 5

@description('First day of the first budgeted month, as yyyy-MM-01. Keep it fixed: a budget\'s start date cannot change.')
param budgetStartDate string

var appName = 'your-move'
var customDomain = 'yourmove.mckayhq.com'
var databaseName = 'your_move'
var databaseUser = 'yourmove'

resource logs 'Microsoft.OperationalInsights/workspaces@2025-02-01' = {
  name: '${appName}-logs'
  location: location
  properties: {
    sku: { name: 'PerGB2018' }
    retentionInDays: 30
    // Stays well inside the free 5 GB a month, so logging cannot run up a bill.
    workspaceCapping: { dailyQuotaGb: json('0.1') }
  }
}

resource environment 'Microsoft.App/managedEnvironments@2025-07-01' = {
  name: '${appName}-env'
  location: location
  properties: {
    appLogsConfiguration: {
      destination: 'log-analytics'
      logAnalyticsConfiguration: {
        customerId: logs.properties.customerId
        sharedKey: logs.listKeys().primarySharedKey
      }
    }
  }
}

// Created in the portal, because Azure issues it only once the domain is on the app. Azure renews it.
resource certificate 'Microsoft.App/managedEnvironments/managedCertificates@2025-07-01' existing = {
  parent: environment
  name: 'yourmove.mckayhq.com-your-mov-261223231836'
}

resource database 'Microsoft.DocumentDB/mongoClusters@2025-09-01' = {
  name: '${appName}-db-${uniqueString(resourceGroup().id)}'
  location: location
  properties: {
    administrator: {
      userName: databaseUser
      password: databasePassword
    }
    serverVersion: '8.0'
    // One free-tier cluster per subscription: 32 GB, no high availability, paused after 60 days without use.
    compute: { tier: 'Free' }
    storage: { sizeGb: 32 }
    sharding: { shardCount: 1 }
    highAvailability: { targetMode: 'Disabled' }
    authConfig: { allowedModes: [ 'NativeAuth' ] }
    publicNetworkAccess: 'Enabled'
  }
}

// Container Apps on the Consumption plan have no fixed outbound address, so the cluster accepts connections from Azure
// services. Its password, and the cluster holding nothing but this app's games, are what protect it.
resource allowAzureServices 'Microsoft.DocumentDB/mongoClusters/firewallRules@2025-09-01' = {
  parent: database
  name: 'AllowAllAzureServices'
  properties: {
    startIpAddress: '0.0.0.0'
    endIpAddress: '0.0.0.0'
  }
}

// The cluster gives a mongodb+srv URI with <user> and <password> placeholders and no database. The server needs the
// database named in the path.
var mongodbUri = replace(
  replace(replace(database.properties.connectionString, '<user>', databaseUser), '<password>', databasePassword),
  '/?',
  '/${databaseName}?'
)

resource app 'Microsoft.App/containerApps@2025-07-01' = {
  name: appName
  location: location
  properties: {
    managedEnvironmentId: environment.id
    configuration: {
      ingress: {
        external: true
        targetPort: 8000
        transport: 'http'
        allowInsecure: false
        // Listed here because a deploy drops any domain the template leaves out.
        customDomains: [
          { name: customDomain, certificateId: certificate.id, bindingType: 'SniEnabled' }
        ]
      }
      secrets: [
        { name: 'mongodb-uri', value: mongodbUri }
      ]
    }
    template: {
      containers: [
        {
          name: appName
          image: image
          resources: {
            cpu: json('0.25')
            memory: '0.5Gi'
          }
          env: [
            { name: 'TRANSPORT', value: 'streamable-http' }
            { name: 'BIND_HOST', value: '0.0.0.0' }
            { name: 'MONGODB_URI', secretRef: 'mongodb-uri' }
            // The app's own address and its custom domain, so the server accepts requests addressed to either.
            { name: 'PUBLIC_HOST', value: '${appName}.${environment.properties.defaultDomain},${customDomain}' }
          ]
        }
      ]
      // Scales to zero when idle, so it costs nothing then; the first request after a quiet spell waits a few seconds.
      scale: {
        minReplicas: 0
        maxReplicas: 2
      }
    }
  }
  dependsOn: [ allowAzureServices ]
}

resource budget 'Microsoft.Consumption/budgets@2024-08-01' = {
  name: '${appName}-monthly'
  properties: {
    category: 'Cost'
    amount: monthlyBudget
    timeGrain: 'Monthly'
    timePeriod: { startDate: budgetStartDate }
    notifications: {
      actual80: {
        enabled: true
        operator: 'GreaterThanOrEqualTo'
        threshold: 80
        thresholdType: 'Actual'
        contactEmails: [ alertEmail ]
      }
      forecast100: {
        enabled: true
        operator: 'GreaterThanOrEqualTo'
        threshold: 100
        thresholdType: 'Forecasted'
        contactEmails: [ alertEmail ]
      }
    }
  }
}

output url string = 'https://${app.properties.configuration.ingress.fqdn}/mcp'
