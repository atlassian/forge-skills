const path = require('path');
const { validate } = require('@forge/manifest');

validate(false, path.join(__dirname, 'manifest.yml'))
  .then((result) => {
    for (const e of result.errors || []) console.error(`${e.level}: ${e.message}`);
    console.log(result.success ? 'manifest.yml is valid' : 'manifest.yml has errors');
    process.exit(result.success ? 0 : 1);
  })
  .catch((err) => {
    console.error(err.message);
    process.exit(2);
  });
