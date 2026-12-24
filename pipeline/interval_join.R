# Can a one-line mix-up move one hospital's uncertainty to another?
# Independent base R experiment. No CMS code is sourced or executed.
# The Python driver supplies two disjoint files by release, with no IDs.
# Use the published prior relationship only. Target bounds are reserved for
# evaluation and never enter the fitted model or the random assignments.

# A minimal example of the group labels in lme4 1.1-37, R/lmer.R:2376-2381.
# A provider can occur more than once. These labels identify draw positions.
check_join <- function() {
  effect <- c(0.2, -0.5, 0.1)
  grp <- reorder(factor(c("1", "2", "3")), effect)
  earlier <- as.integer(grp)
  revised <- as.integer(as.character(grp))
  stopifnot(identical(earlier, c(3L, 1L, 2L)), identical(revised, 1:3))
  # Invert the destination key to obtain the donor for each recipient.
  stopifnot(identical(order(earlier), c(2L, 3L, 1L)))
  data.frame(donor = revised, earlier_destination = earlier, revised_destination = revised)
}

# Approximate conditional uncertainty with the typical width for a given
# exposure in the prior file. A single common baseline risk reduces the standardized
# rate calculation to a probability. Actual patients have different risks.
predict_sd <- function(training, target) {
  p <- training$score / 100
  span <- qlogis(training$upper / 100) - qlogis(training$lower / 100)
  info <- training$cases * p * (1 - p)
  precision <- (2 * qnorm(0.975) / span)^2
  fit <- lm(precision ~ info)
  q <- target$score / 100
  fitted <- predict(fit, data.frame(info = target$cases * q * (1 - q)))
  stopifnot(all(is.finite(fitted)), all(fitted > 0))
  1 / sqrt(fitted)
}

simulate_bounds <- function(target, sd, draws = 4500L, base_seed = 123456L) {
  n <- nrow(target)
  stopifnot(length(sd) == n, all(sd > 0), all(target$cases >= 25),
            all(target$score > 0 & target$score < 100))
  # Input rows follow increasing public facility ID. Hospital effects in a
  # production refit are unavailable. Approximate their order with the score.
  center <- qlogis(target$score / 100)
  label <- as.integer(factor(as.character(seq_len(n))))
  original <- fixed <- reverse <- shuffled <- matrix(NA_real_, nrow = n, ncol = draws)
  RNGkind("Mersenne-Twister", "Inversion", "Rejection")
  for (b in seq_len(draws)) {
    set.seed(base_seed + b)
    id <- sort.int(sample.int(n, n, replace = TRUE), method = "radix")
    noise <- sd[id] * rnorm(n)
    pick <- runif(n)
    # The earlier join uses the factor code. Ordering by effect and breaking
    # ties by text label is equivalent to inverting that code for this draw.
    donor <- order(center[id], label, method = "radix")
    # Rival assignments check how much the direction of sorting matters.
    # Draw the permutation last so all four use the same noise and picks.
    high <- order(-center[id], label, method = "radix")
    random <- sample.int(n)
    # Both the random intercept perturbation AND the duplicate tiebreaker
    # travel with the donor. Keep only the lowest pick per recipient.
    first <- !duplicated(id)
    recipient <- id[first]
    retain <- function(key) {
      ranked <- order(id, pick[key], method = "radix")
      noise[key[ranked[first]]]
    }
    original[recipient, b] <- retain(donor)
    fixed[recipient, b] <- retain(seq_len(n))
    reverse[recipient, b] <- retain(high)
    shuffled[recipient, b] <- retain(random)
  }
  # Missing appearances stay missing. R's default type 7 interpolates on
  # the probability scale, before rounding to published percentage points.
  bounds <- function(x) {
    t(vapply(seq_len(n), function(i) {
      values <- x[i, ]
      probs <- plogis(center[i] + values[!is.na(values)])
      quantile(probs, c(0.025, 0.975), names = FALSE, type = 7)
    }, numeric(2)))
  }
  list(earlier = bounds(original), revised = bounds(fixed),
       descending = bounds(reverse), random = bounds(shuffled))
}

evaluate <- function(estimate, target) {
  # Compare both endpoints on the same row as integer tenths of a point.
  # Matching by chance is possible. Never export facility-level estimates.
  observed <- as.matrix(target[c("lower", "upper")])
  truth <- round(observed * 10)
  modeled <- round(estimate, digits = 3) * 1000
  delta <- abs(round(modeled) - truth)
  stopifnot(all(is.finite(delta)), all(estimate[, 2] > estimate[, 1]))
  width <- function(a) log(a[, 2] / a[, 1])
  c(n = nrow(estimate), lower = sum(delta[, 1] == 0), upper = sum(delta[, 2] == 0),
    both = sum(rowSums(delta) == 0), error_tenths = sum(delta),
    width_r = round(cor(width(estimate), width(observed)), 5))
}

run_trial <- function(training, target, draws = 4500L, base_seed = 123456L) {
  check_join()
  inputs <- target[c("cases", "score")]
  estimates <- simulate_bounds(inputs, predict_sd(training, inputs), draws, base_seed)
  t(vapply(estimates, evaluate, numeric(6), target = target))
}

# Use with the ID-free inputs exported by pipeline.interval_join. Write
# just the aggregate comparison, never the simulated hospital bounds.
run_file <- function(directory, measure, training, target) {
  path <- function(date) file.path(directory, paste0(measure, date, ".csv"))
  results <- run_trial(read.csv(path(training)), read.csv(path(target)))
  write.csv(results, file.path(directory, paste0(measure, target, ".out")))
  invisible(results)
}
