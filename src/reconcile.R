# From the project root: Rscript src/reconcile.R
raw <- read.csv("data/nhs_icb_items.csv", stringsAsFactors = FALSE)
monthly <- read.csv("outputs/monthly.csv", stringsAsFactors = FALSE)
stopifnot(!anyDuplicated(raw[c("month", "region_code", "icb_code")]))
totals <- aggregate(items ~ month + region, raw, sum)
observed <- subset(monthly, !is.na(actual), select = c(month, region, actual))
stopifnot(!anyDuplicated(observed[c("month", "region")]))
check <- merge(totals, observed, by = c("month", "region"), all = TRUE)
check$difference <- check$items - check$actual
stopifnot(nrow(check) == 108L, !anyNA(check), all(check$difference == 0))
write.csv(check, "outputs/r_reconciliation.csv", row.names = FALSE)
cat(sprintf("PASS: %d regional monthly totals reconciled from %d ICB rows.\n", nrow(check), nrow(raw)))
