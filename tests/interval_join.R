# Run from the project root with Rscript --vanilla tests/interval_join.R.
# These fixtures exercise only our independent implementation.
source("pipeline/interval_join.R")
stopifnot(check_join()$earlier_destination == c(3L, 1L, 2L))

# Check the vectorized shortcut against literal factor conversion. Include
# ties, repeated hospitals, and sample labels "10" and "2" in the same draw.
scores <- c(3.4, 1.7, 4, 4, 1.5, 2, 3, 4, 4.2, 1.7, 2.5)
toy <- data.frame(score = scores, cases = 100L)
sds <- seq_along(scores) / 20
n <- nrow(toy)
draws <- 60L
trial <- simulate_bounds(toy, sds, draws)
reference <- function(earlier) {
  values <- matrix(NA_real_, n, draws)
  for (b in seq_len(draws)) {
    set.seed(123456L + b)
    id <- sort(sample.int(n, n, replace = TRUE))
    grp <- reorder(factor(as.character(seq_len(n))), scores[id])
    key <- if (earlier) as.integer(grp) else as.integer(as.character(grp))
    noise <- sds[id] * rnorm(n)
    pick <- runif(n)
    # A literal join by destination, followed by one result per hospital.
    for (i in unique(id)) {
      candidates <- which(id[key] == i)
      chosen <- candidates[which.min(pick[candidates])]
      values[i, b] <- plogis(qlogis(scores[i] / 100) + noise[chosen])
    }
  }
  t(apply(values, 1, quantile, c(.025, .975), na.rm = TRUE, names = FALSE))
}
stopifnot(identical(trial$earlier, reference(TRUE)),
          identical(trial$revised, reference(FALSE)))

# Lower and upper matches on separate rows must never form a matched pair.
truth <- data.frame(lower = c(1.2, 2.3), upper = c(4.5, 5.6))
estimate <- cbind(c(.0121, .022), c(.046, .0562))
measured <- evaluate(estimate, truth)
stopifnot(measured["both"] == 0, measured["lower"] == 1, measured["upper"] == 1,
          measured["error_tenths"] == 2)
