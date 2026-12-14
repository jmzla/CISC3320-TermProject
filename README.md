# PyShell OS

CISC 3320 – Operating Systems
Term Project – Fall 2026
Student: Jiaming Zhu

## 1. Project Overview

PyShell OS is a small operating system simulation written in Python. It combines five operating system concepts into one shell:

- Shell and job control
- CPU scheduling
- Concurrency and synchronization
- Memory management
- Persistent file system

The system runs real Linux processes and collects actual process information.

## 2. Requirements

- Linux (tested on Debian)
- Python 3.11
- No external Python packages required

## 3. How to Run

Start the shell:

```bash
python3 pyshell.py
```

To use a separate disk image:

```bash
python3 pyshell.py demo.img
```

The disk image is created automatically if it does not exist.

## 4. Project Files

| File                | Description                              |
| ------------------- | ---------------------------------------- |
| pyshell.py          | Main shell and command interface         |
| job_manager.py      | Process execution and job control        |
| scheduler.py        | FCFS scheduling and job queue            |
| memory_manager.py   | Process memory statistics and allocation |
| allocator.py        | Toy memory allocator                     |
| toyfs.py            | Persistent toy file system               |
| storage_manager.py  | History, job logs, and aliases           |
| test_allocator.py   | Memory allocator tests                   |
| test_toyfs.py       | File system tests                        |
| test_integration.py | Integrated system tests                  |

## 5. Available Commands

| Command              | Description                                   |
| -------------------- | --------------------------------------------- |
| help                 | Display available commands                    |
| jobs                 | Display jobs and their status                 |
| command &            | Run a background process                      |
| fg ID                | Wait for a job in the foreground              |
| bg ID                | Resume a stopped job                          |
| stop ID              | Suspend a running job                         |
| kill ID              | Terminate a job                               |
| submit command       | Add a job to the scheduling queue             |
| schedule             | Execute queued jobs using FCFS                |
| policy fcfs          | Display or select FCFS                        |
| memstat              | Display real and simulated memory information |
| fsstat               | Display file system statistics                |
| fsls path            | List toy file system contents                 |
| fscat path           | Read a toy file                               |
| history              | Display command history                       |
| alias                | Display saved aliases                         |
| alias name='command' | Create an alias                               |
| cd directory         | Change the current directory                  |
| exit                 | Close the shell and save the disk image       |

## 6. System Design

### Shell and Job Control

The Job Manager uses subprocess.Popen to execute real Linux processes. It supports foreground and background execution, process suspension, resumption, and termination. Process output is collected using communicate(), which also waits for the child process to finish.

### CPU Scheduling

The scheduler uses First Come, First Served (FCFS). Submitted jobs are stored in a FIFO queue and executed in order by a worker thread.

Waiting time is calculated from submission to execution. Turnaround time is calculated from submission to completion. Both measurements use real elapsed time.

### Concurrency and Synchronization

The shell acts as a producer and the scheduler worker acts as a consumer. Python's thread-safe Queue protects the scheduling queue.

Threading locks protect the shared job table, memory allocator, scheduling results, and file system operations.

Background jobs can run concurrently with scheduled jobs.

### Memory Management

The system reads RSS and VSZ from the Linux /proc file system.

The toy allocator uses a 65,536-byte memory pool. Each running job receives a simulated allocation based on its command size. Memory is released when the job finishes, and adjacent free blocks are merged.

### File System

The toy file system uses a 64 KB bytearray disk image.

- Block size: 256 bytes
- Total blocks: 256
- Data blocks: 237
- Total inodes: 64
- Direct pointers: 10 per inode
- Indirect pointers: 1 per inode

Command history, job logs, and aliases are stored inside the toy file system. The disk image is saved after changes and when the shell exits.

## 7. Example Usage

Start with a new disk image:

```bash
python3 pyshell.py example.img
```

Enter the following commands:

```text
fsstat
echo hello
sleep 60 &
jobs
memstat
stop 2
bg 2
kill 2
submit sleep 2
submit sleep 1
submit echo FCFS
schedule
fsls /logs
fscat /logs/job1
alias hi='echo HelloWorld'
hi
history
fsstat
exit
```

Restart using the same disk image:

```bash
python3 pyshell.py example.img
```

Enter:

```text
alias
hi
history
fsls /logs
fscat /logs/job1
fsstat
exit
```

The saved history, job logs, and aliases should still be available.

## 8. Actual Test Results

### CPU Scheduling

The following results were recorded during a shell test:

| Job       | Waiting Time (s) | Turnaround Time (s) |
| --------- | ---------------: | ------------------: |
| sleep 2   |           18.819 |              20.823 |
| sleep 1   |           16.246 |              17.260 |
| echo FCFS |           13.041 |              13.045 |
| Average   |           16.035 |              17.043 |

Waiting time includes the time between submitting a job and running the schedule command.

### Memory Management

A running sleep process produced the following results:

- PID: 2630
- RSS: 904 KB
- VSZ: 5472 KB
- Toy memory used: 9 bytes
- Toy memory free: 65527 bytes
- Fragmentation: 0.0%

### File System

| Stage                                 | Used Inodes | Used Data Blocks |
| ------------------------------------- | ----------: | ---------------: |
| Initial                               |        5/64 |            4/237 |
| After first session                   |       11/64 |           11/237 |
| After restart and additional commands |       12/64 |           13/237 |

History, job logs, and aliases remained available after restarting the shell.

## 9. Testing

Run the individual and integrated tests:

```bash
python3 test_allocator.py
python3 test_toyfs.py
python3 test_integration.py
```

Repeat the integration test:

```bash
for i in 1 2 3 4 5; do
    timeout 30s python3 test_integration.py || break
done
```

During development, the integration test passed 26 times. Each test executed 15 real jobs, for a total of 390 job executions.

The tests checked:

- Job completion
- Job log persistence
- Child process cleanup
- Toy memory leaks
- File system consistency
- Restart persistence

An immediate shutdown test also completed successfully with exit code 0.
