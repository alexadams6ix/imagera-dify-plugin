# Changelog

## 0.1.2

- A dropped connection can no longer lead to a second paid run. The start is repeated under the same key, a run that goes on is handed back with its id, and a file that cannot be fetched comes as a link.

## 0.1.1

- The price check also names the most a run can cost, when a backup server has to finish it. Until now it only gave the first price.

## 0.1.0

- First version: pictures, videos, speech and music, any other model by its id, price checks, a price limit per run.
