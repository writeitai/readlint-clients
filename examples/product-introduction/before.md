# Introducing tracefold.example

tracefold.example brings session views and failure lanes to your local workflow.

Each lane uses a run capsule. You can select a capsule, expand its lanes and inspect the view.

This article describes how the pieces fit together.

## Follow one failed test

tracefold.example is a fictional local log viewer that groups saved output by test. When tests run in parallel, messages from different tests can be mixed together. Finding one error may mean scrolling past output from other tests.

A session view shows one saved test run. A run capsule is the file containing that run's messages and test labels. A failure lane groups the messages labelled with one failed test.

Choose a failed test to read its labelled messages in their original order. Searching a terminal log can locate the same error text, but the surrounding lines may belong to other tests. Grouping by the test label brings that test's context together.

## Keep unlabelled lines in context

A line without a test label stays in the full run view. It could describe shared setup or a problem outside any individual test, so the viewer does not guess which test owns it.

Read the full run alongside the failed test's messages when you need that shared context. Grouping helps you navigate the saved output; you still investigate the cause and decide how to fix the test.
