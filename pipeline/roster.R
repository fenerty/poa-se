# Can anonymous low-volume positions help recreate published intervals?
# Load pipeline/interval_join.R first. Use the same disclosed cohort, May
# calibration, bootstrap seeds, duplicate rule, rounding, and error metrics.
# All simulated inputs below are hypothetical. Only score visible intervals.

# One synthetic roster per scenario. Visit counts adjust donor uncertainty
# and score spread, never the chance of inclusion in a bootstrap draw.
make_roster <- function(training, public, shown, national, count = 0L, seed = 71231L) {
  stopifnot(sum(shown) == nrow(public), national > 0, national < 1,
            count %in% 0:24, any(!shown))
  n <- sum(!shown)
  set.seed(seed)
  mixed <- sample.int(24L, n, replace = TRUE)
  cases <- if (count == 0L) mixed else rep(count, n)
  # Reuse the fitted precision curve. Treat the zero-volume intercept as a
  # prior precision. Both zero and sub-25 volumes are extrapolations.
  prior <- predict_sd(training, data.frame(cases = 0, score = 100 * national))
  residual <- predict_sd(training, data.frame(cases = cases, score = 100 * national))
  between <- prior^2 - residual^2
  stopifnot(all(between > 0))
  # Approximate shrinkage around the national rate on the logit scale.
  # The same standard-normal draws are shared across every count setting.
  center <- scale <- numeric(length(shown))
  center[shown] <- qlogis(public$score / 100)
  scale[shown] <- predict_sd(training, public)
  center[!shown] <- qlogis(national) + rnorm(n) * sqrt(between)
  scale[!shown] <- residual
  list(center = center, scale = scale)
}

# Relocate just the gaps. Preserve relative order within the visible and
# added groups. Map each original position to its new place in the list.
move_gaps <- function(shown, seed = 38221L) {
  set.seed(seed)
  alternate <- sample(shown)
  pos <- integer(length(shown))
  pos[shown] <- which(alternate)
  pos[!shown] <- which(!alternate)
  pos
}

# In one assignment, id is the sorted recipient vector. Each element of
# donor points to a sampled appearance carrying both noise and tie-breaker.
# The recipient indices include small hospitals, but we only retain public
# predictions. The visible hospitals always remain in their original order.
retain_visible <- function(id, donor, pick, noise, shown) {
  first <- !duplicated(id)
  # Use the order of the contiguous groups, even for the placebo where
  # original IDs no longer increase. The first-row mask is in that order.
  take <- order(cumsum(first), pick[donor], method = "radix")
  noise[donor[take[first & shown[id]]]]
}

# Process small groups of scenarios to bound peak memory. Resetting the
# seed by iteration keeps the resample and noise identical across groups.
simulate_roster <- function(training, target, shown, national, counts = 0L,
                            draws = 4500L, seed = 71231L, placements = NULL) {
  RNGkind("Mersenne-Twister", "Inversion", "Rejection")
  inputs <- target[c("cases", "score")]
  n <- length(shown)
  pos <- move_gaps(shown)
  arrival <- cumsum(shown)
  label <- as.integer(factor(as.character(seq_len(n))))
  models <- lapply(counts, function(k) make_roster(training, inputs, shown, national, k, seed))
  # Count zero is the code for the mixed 1-24 scenario, never a case count.
  controls <- identical(counts, 0L)
  keys <- if (controls) c("mixed", "moved", "own", "random") else paste0("n", counts)
  # Compare recorded locations with a series of independently relocated
  # gap patterns. Repeat the first control as a reproducibility check.
  if (length(placements)) {
    stopifnot(controls)
    keys <- paste0("p", placements)
    alternatives <- lapply(placements, function(i) move_gaps(shown, 38220L + i))
  }
  values <- lapply(keys, function(key) matrix(NA_real_, sum(shown), draws))
  names(values) <- keys
  for (b in seq_len(draws)) {
    set.seed(123456L + b)
    id <- sort.int(sample.int(n, n, replace = TRUE), method = "radix")
    z <- rnorm(n)
    pick <- runif(n)
    rows <- arrival[id[!duplicated(id) & shown[id]]]
    if (length(placements)) {
      model <- models[[1]]
      donor <- order(model$center[id], label, method = "radix")
      noise <- model$scale[id] * z
      for (k in seq_along(alternatives)) {
        moved <- id[order(alternatives[[k]][id], method = "radix")]
        values[[k]][rows, b] <- retain_visible(moved, donor, pick, noise, shown)
      }
      next
    }
    for (k in seq_along(models)) {
      model <- models[[k]]
      donor <- order(model$center[id], label, method = "radix")
      noise <- model$scale[id] * z
      values[[k]][rows, b] <- retain_visible(id, donor, pick, noise, shown)
    }
    if (controls) {
      # Hold the sampled multiplicities and donor stream fixed. Only the
      # recipient locations move. A separate control shuffles all donors.
      moved <- id[order(pos[id], method = "radix")]
      values$moved[rows, b] <- retain_visible(moved, donor, pick, noise, shown)
      values$own[rows, b] <- retain_visible(id, seq_len(n), pick, noise, shown)
      values$random[rows, b] <- retain_visible(id, sample.int(n), pick, noise, shown)
    }
  }
  center <- qlogis(inputs$score / 100)
  evaluate_visible <- function(x) {
    bounds <- t(vapply(seq_along(center), function(i) {
      v <- x[i, ]
      quantile(plogis(center[i] + v[!is.na(v)]), c(.025, .975), names = FALSE, type = 7)
    }, numeric(2)))
    evaluate(bounds, target)
  }
  t(vapply(values, evaluate_visible, numeric(6)))
}

run_roster <- function(directory, measure, training, target, counts = 0L, seed = 71231L, placements = NULL) {
  path <- function(date, ext) file.path(directory, paste0(measure, date, ext))
  mask <- scan(path(target, ".mask"), quiet = TRUE)
  stopifnot(all(mask[-1] %in% 0:1))
  simulate_roster(read.csv(path(training, ".csv")), read.csv(path(target, ".csv")),
                  as.logical(mask[-1]), mask[1] / 100, counts, seed = seed, placements = placements)
}

# The Python collector checks a complete block for each edition and refuses
# partial grids. Run all 24 fixed-count scenarios only for August.
write_roster <- function(directory, measure) {
  dates <- c("2025-04-30", "2026-05-13", "2026-08-13")
  for (j in 1:2) {
    target <- dates[j+1]
    out <- function(name) file.path(directory, paste0(measure, target, ".", name, ".out"))
    x <- run_roster(directory, measure, dates[j], target)
    write.csv(x, out("matched0L"))
    if (j == 2L) for (start in c(1L, 5L, 9L)) {
      x <- run_roster(directory, measure, dates[j], target, placements = start:(start+3L))
      write.csv(x, out(paste0("place", start)))
    }
    if (j == 2L) for (start in seq(1L, 21L, 4L)) {
      x <- run_roster(directory, measure, dates[j], target, start:(start+3L))
      write.csv(x, out(paste0("count", start)))
    }
  }
}
