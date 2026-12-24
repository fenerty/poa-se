# Rscript --vanilla tests/roster.R
# No CMS records or external packages are needed for these checks.
source("pipeline/interval_join.R")
source("pipeline/roster.R")

# A moved placeholder can occur before a smaller original ID. The winning
# duplicate carries its donor's selection key as well as its perturbation.
shown <- c(TRUE, FALSE, TRUE, TRUE, FALSE)
id <- c(2, 1, 1, 5, 3, 4, 4)
donor <- c(2, 1, 6, 4, 3, 7, 5)
pick <- c(.9, .1, .4, .5, .7, .2, .3)
noise <- 10 * 1:7
stopifnot(identical(retain_visible(id, donor, pick, noise, shown), c(60, 30, 70)))
# Independent, literal selection after moving repeated recipients.
for (s in 1:40) {
  set.seed(s)
  sampled <- sample.int(length(shown), 25L, replace = TRUE)
  pos <- move_gaps(shown, seed = s + 100L)
  moved <- sampled[order(pos[sampled])]
  k <- sample.int(25)
  p <- runif(25)
  e <- rnorm(25)
  reference <- vapply(sort(unique(moved[shown[moved]])), function(i) {
    donors <- k[moved == i]
    e[donors[which.min(p[donors])]]
  }, numeric(1))
  stopifnot(identical(reference, retain_visible(moved, k, p, e, shown)))
  # With the original ordered slots, grouping by ID and by consecutive
  # run number are identical for every count setting.
  idx <- sort(sampled)
  take <- order(idx, p[k], method = "radix")
  expected <- e[k[take[!duplicated(idx) & shown[idx]]]]
  stopifnot(identical(expected, retain_visible(idx, k, p, e, shown)))
}

training <- data.frame(cases = c(50, 120, 250), score = c(10, 11, 12),
                       lower = c(5, 6, 8), upper = c(20, 19, 17))
inputs <- training[c("cases", "score")]
low <- make_roster(training, inputs, shown, 0.11, 1L)
high <- make_roster(training, inputs, shown, 0.11, 24L)
stopifnot(all(low$scale[!shown] > high$scale[!shown]),
          identical(low$center[shown], high$center[shown]),
          identical(low$scale[shown], high$scale[shown]))
# With public inputs and identical draws, revised assignments must be
# invariant to all synthetic counts and sorting scores.
a <- simulate_roster(training, training, shown, .11, draws = 90L)
b <- simulate_roster(training, training, shown, .11, draws = 90L, seed = 87L)
stopifnot(identical(a["own", ], b["own", ]), all(a[, "n"] == 3))
