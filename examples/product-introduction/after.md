# Introducing tracefold.example

tracefold.example is a local log viewer that groups output by test. When tests run in parallel, their messages can be mixed together in the terminal.

If one test fails, you may scroll through messages from other tests to find its error. Grouping the lines lets you read that test's output together.

This article follows one failed test from a saved log to its surrounding messages. It explains why lines can be grouped and when they must remain together.

## Follow one failed test

tracefold.example is a fictional local log viewer that groups saved output by test. When tests run in parallel, messages from different tests can be mixed together. Finding one error may mean scrolling past output from other tests.

A session view shows one saved test run. A run capsule is the file containing that run's messages and test labels. A failure lane groups the messages labelled with one failed test.

Choose a failed test to read its labelled messages in their original order. Searching a terminal log can locate the same error text, but the surrounding lines may belong to other tests. Grouping by the test label brings that test's context together.

## Keep unlabelled lines in context

A line without a test label stays in the full run view. It could describe shared setup or a problem outside any individual test, so the viewer does not guess which test owns it.

Read the full run alongside the failed test's messages when you need that shared context. Grouping helps you navigate the saved output; you still investigate the cause and decide how to fix the test.
