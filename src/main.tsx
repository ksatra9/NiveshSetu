const workspace = /^\/(financial-readiness|digital-twin|shadow-investment|adaptive-sip|analytics|ai-companion|learn-investing|compare-options)\/?$/
if (workspace.test(location.pathname)) void import('../frontend/src/main')
else void import('./practice')
