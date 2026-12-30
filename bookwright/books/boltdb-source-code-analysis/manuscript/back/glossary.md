# 术语表

<!-- auto-glossary:start -->
## B

- **batch**：第1章涉及的类型 `batch`，定义于 `db.go:690`，实现行 50 行（不含注释与空行）；源码未附注释，按声明为类型，50 行、0 个公开入口。（第1章）

- **BenchCommand**：第6章涉及的类型 `BenchCommand`，定义于 `cmd/bolt/main.go:885`，实现行 356 行（不含注释与空行），公开入口 2 个（如 `ParseFlags`、`Run`）；源码注释：BenchCommand represents the "bench" command execution。（第6章）

- **BenchCommand.ParseFlags**：`BenchCommand.ParseFlags` 是 `BenchCommand` 的公开入口，定义于 `cmd/bolt/main.go:942`；职责：ParseFlags parses the command line flags（第6章 §6.8）。（第6章）

- **BenchCommand.Run**：`BenchCommand.Run` 是 `BenchCommand` 的公开入口，定义于 `cmd/bolt/main.go:901`；职责：Run executes the "bench" command（第6章 §6.8）。（第6章）

- **BenchOptions**：第6章涉及的类型 `BenchOptions`，定义于 `cmd/bolt/main.go:1275`，实现行 17 行（不含注释与空行）；源码注释：BenchOptions represents the set of options that can be passed to "bolt bench"。（第6章）

- **BenchResults**：第6章涉及的类型 `BenchResults`，定义于 `cmd/bolt/main.go:1294`，实现行 32 行（不含注释与空行），公开入口 4 个（如 `ReadOpDuration`、`ReadOpsPerSecond`、`WriteOpDuration`、`WriteOpsPerSecond`）；源码注释：BenchResults represents the performance results of the benchmark。（第6章）

- **BenchResults.ReadOpDuration**：`BenchResults.ReadOpDuration` 是 `BenchResults` 的公开入口，定义于 `cmd/bolt/main.go:1319`；职责：Returns the duration for a single read operation（第6章 §6.8）。（第6章）

- **BenchResults.ReadOpsPerSecond**：`BenchResults.ReadOpsPerSecond` 是 `BenchResults` 的公开入口，定义于 `cmd/bolt/main.go:1327`；职责：Returns average number of read operations that can be performed per second（第6章 §6.8）。（第6章）

- **BenchResults.WriteOpDuration**：`BenchResults.WriteOpDuration` 是 `BenchResults` 的公开入口，定义于 `cmd/bolt/main.go:1302`；职责：Returns the duration for a single write operation（第6章 §6.8）。（第6章）

- **BenchResults.WriteOpsPerSecond**：`BenchResults.WriteOpsPerSecond` 是 `BenchResults` 的公开入口，定义于 `cmd/bolt/main.go:1310`；职责：Returns average number of write operations that can be performed per second（第6章 §6.8）。（第6章）

- **bolt**：第1、2、3、4、5章主责源码包，包含 23 个生产文件、4,541 行实现，清单列出 11 个公开单元、58 个公开入口。源码注释：Package bolt implements a low-level key/value store in pure Go（第1章、第2章、第3章、第4章、第5章、第6章）

- **branchPageElement**：第5章涉及的类型 `branchPageElement`，定义于 `page.go:97`，实现行 9 行（不含注释与空行）；源码注释：branchPageElement represents a node on a branch page。（第3章、第4章、第5章）

- **Bucket**：第2章涉及的类型 `Bucket`，定义于 `bucket.go:36`，实现行 593 行（不含注释与空行），公开入口 16 个（如 `Bucket`、`CreateBucket`、`CreateBucketIfNotExists`、`Cursor`）；源码注释：Bucket represents a collection of key/value pairs inside the database。（第1章、第2章、第3章、第4章、第5章、第6章）

- **bucket**：第2章涉及的类型 `bucket`，定义于 `bucket.go:56`，实现行 4 行（不含注释与空行）；源码注释：bucket represents the on-file representation of a bucket。（第1章、第2章、第3章、第4章、第5章）

- **Bucket.CreateBucket**：`Bucket.CreateBucket` 是 `Bucket` 的公开入口，定义于 `bucket.go:161`；职责：CreateBucket creates a new bucket at the given key and returns the new bucket（第2章 §2.8）。（第2章、第3章）

- **Bucket.CreateBucketIfNotExists**：`Bucket.CreateBucketIfNotExists` 是 `Bucket` 的公开入口，定义于 `bucket.go:205`；职责：CreateBucketIfNotExists creates a new bucket if it doesn't already exist and returns a reference to it（第2章 §2.8）。（第2章、第3章）

- **Bucket.Cursor**：`Bucket.Cursor` 是 `Bucket` 的公开入口，定义于 `bucket.go:89`；职责：Cursor creates a cursor associated with the bucket（第2章 §2.8）。（第1章、第2章、第3章）

- **Bucket.Delete**：`Bucket.Delete` 是 `Bucket` 的公开入口，定义于 `bucket.go:317`；职责：Delete removes a key from the bucket（第2章 §2.8）。（第2章）

- **Bucket.DeleteBucket**：`Bucket.DeleteBucket` 是 `Bucket` 的公开入口，定义于 `bucket.go:217`；职责：DeleteBucket deletes a bucket at the given key（第2章 §2.8）。（第2章、第3章）

- **Bucket.ForEach**：`Bucket.ForEach` 是 `Bucket` 的公开入口，定义于 `bucket.go:384`；职责：ForEach executes a function for each key/value pair in a bucket（第2章 §2.8）。（第2章、第3章）

- **Bucket.Get**：`Bucket.Get` 是 `Bucket` 的公开入口，定义于 `bucket.go:266`；职责：Get retrieves the value for a key in the bucket（第2章 §2.8）。（第2章）

- **Bucket.NextSequence**：`Bucket.NextSequence` 是 `Bucket` 的公开入口，定义于 `bucket.go:362`；职责：NextSequence returns an autoincrementing integer for the bucket（第2章 §2.8）。（第2章）

- **Bucket.Put**：`Bucket.Put` 是 `Bucket` 的公开入口，定义于 `bucket.go:285`；职责：Put sets the value for a key in the bucket（第2章 §2.8）。（第2章）

- **Bucket.Root**：`Bucket.Root` 是 `Bucket` 的公开入口，定义于 `bucket.go:77`；职责：Root returns the root of the bucket（第2章 §2.8）。（第2章）

- **Bucket.Sequence**：`Bucket.Sequence` 是 `Bucket` 的公开入口，定义于 `bucket.go:340`；职责：Sequence returns the current integer for the bucket without incrementing it（第2章 §2.8）。（第2章）

- **Bucket.SetSequence**：`Bucket.SetSequence` 是 `Bucket` 的公开入口，定义于 `bucket.go:343`；职责：SetSequence updates the sequence number for the bucket（第2章 §2.8）。（第2章）

- **Bucket.Stats**：`Bucket.Stats` 是 `Bucket` 的公开入口，定义于 `bucket.go:398`；职责：Stat returns stats on a bucket（第2章 §2.8）。（第2章）

- **Bucket.Tx**：`Bucket.Tx` 是 `Bucket` 的公开入口，定义于 `bucket.go:72`；职责：Tx returns the tx of the bucket（第2章 §2.8）。（第2章）

- **Bucket.Writable**：`Bucket.Writable` 是 `Bucket` 的公开入口，定义于 `bucket.go:82`；职责：Writable returns whether the bucket is writable（第2章 §2.8）。（第2章、第3章、第4章）

- **BucketStats**：第2章涉及的类型 `BucketStats`，定义于 `bucket.go:730`，实现行 40 行（不含注释与空行），公开入口 1 个（如 `Add`）；源码注释：BucketStats records statistics about resources used by a bucket。（第1章、第2章、第3章、第4章、第5章、第6章）

- **BucketStats.Add**：`BucketStats.Add` 是 `BucketStats` 的公开入口，定义于 `bucket.go:753`（第2章 §2.8）。（第2章）

## C

- **call**：第1章涉及的类型 `call`，定义于 `db.go:685`，实现行 4 行（不含注释与空行）；源码未附注释，按声明为类型，4 行、0 个公开入口。（第1章、第2章、第3章、第4章、第5章、第6章）

- **CheckCommand**：第6章涉及的类型 `CheckCommand`，定义于 `cmd/bolt/main.go:146`，实现行 70 行（不含注释与空行），公开入口 2 个（如 `Run`、`Usage`）；源码注释：CheckCommand represents the "check" command execution。（第6章）

- **CheckCommand.Run**：`CheckCommand.Run` 是 `CheckCommand` 的公开入口，定义于 `cmd/bolt/main.go:162`；职责：Run executes the command（第6章 §6.8）。（第6章）

- **CheckCommand.Usage**：`CheckCommand.Usage` 是 `CheckCommand` 的公开入口，定义于 `cmd/bolt/main.go:217`；职责：Usage returns the help message（第6章 §6.8）。（第6章）

- **cmd/bolt**：第6章主责源码包，包含 1 个生产文件、1,740 行实现，清单列出 15 个公开单元、32 个公开入口。（第1章、第2章、第3章、第4章、第5章、第6章）

- **CompactCommand**：第6章涉及的类型 `CompactCommand`，定义于 `cmd/bolt/main.go:1538`，实现行 181 行（不含注释与空行），公开入口 2 个（如 `Run`、`Usage`）；源码注释：CompactCommand represents the "compact" command execution。（第6章）

- **CompactCommand.Run**：`CompactCommand.Run` 是 `CompactCommand` 的公开入口，定义于 `cmd/bolt/main.go:1558`；职责：Run executes the command（第6章 §6.8）。（第6章）

- **CompactCommand.Usage**：`CompactCommand.Usage` 是 `CompactCommand` 的公开入口，定义于 `cmd/bolt/main.go:1725`；职责：Usage returns the help message（第6章 §6.8）。（第6章）

- **Cursor**：第4章涉及的类型 `Cursor`，定义于 `cursor.go:18`，实现行 314 行（不含注释与空行），公开入口 7 个（如 `Bucket`、`Delete`、`First`、`Last`）；源码注释：Cursor represents an iterator that can traverse over all key/value pairs in a bucket in sorted order。（第1章、第2章、第3章、第4章、第5章、第6章）

- **Cursor.Bucket**：`Cursor.Bucket` 是 `Cursor` 的公开入口，定义于 `cursor.go:24`；职责：Bucket returns the bucket that this cursor was created from（第4章 §4.8）。（第4章）

- **Cursor.Delete**：`Cursor.Delete` 是 `Cursor` 的公开入口，定义于 `cursor.go:135`；职责：Delete removes the current key/value under the cursor from the bucket（第4章 §4.8）。（第4章）

- **Cursor.First**：`Cursor.First` 是 `Cursor` 的公开入口，定义于 `cursor.go:31`；职责：First moves the cursor to the first item in the bucket and returns its key and value（第4章 §4.8）。（第4章）

- **Cursor.Last**：`Cursor.Last` 是 `Cursor` 的公开入口，定义于 `cursor.go:55`；职责：Last moves the cursor to the last item in the bucket and returns its key and value（第4章 §4.8）。（第4章）

- **Cursor.Next**：`Cursor.Next` 是 `Cursor` 的公开入口，定义于 `cursor.go:73`；职责：Next moves the cursor to the next item in the bucket and returns its key and value（第4章 §4.8）。（第4章）

- **Cursor.Prev**：`Cursor.Prev` 是 `Cursor` 的公开入口，定义于 `cursor.go:85`；职责：Prev moves the cursor to the previous item in the bucket and returns its key and value（第4章 §4.8）。（第4章）

- **Cursor.Seek**：`Cursor.Seek` 是 `Cursor` 的公开入口，定义于 `cursor.go:117`；职责：Seek moves the cursor to a given key and returns it（第4章 §4.8）。（第4章）

## D

- **DB**：第1章涉及的类型 `DB`，定义于 `db.go:45`，实现行 570 行（不含注释与空行），公开入口 12 个（如 `Batch`、`Begin`、`Close`、`GoString`）；源码注释：DB represents a collection of buckets persisted to a file on disk。（第1章、第2章、第3章、第4章、第5章、第6章）

- **DB.Batch**：`DB.Batch` 是 `DB` 的公开入口，定义于 `db.go:660`；职责：Batch calls fn as part of a batch（第1章 §1.8）。（第1章）

- **DB.Begin**：`DB.Begin` 是 `DB` 的公开入口，定义于 `db.go:459`；职责：Begin starts a new transaction（第1章 §1.8）。（第1章）

- **DB.Close**：`DB.Close` 是 `DB` 的公开入口，定义于 `db.go:391`；职责：Close releases all database resources（第1章 §1.8）。（第1章）

- **DB.GoString**：`DB.GoString` 是 `DB` 的公开入口，定义于 `db.go:138`；职责：GoString returns the Go string representation of the database（第1章 §1.8）。（第1章）

- **DB.Info**：`DB.Info` 是 `DB` 的公开入口，定义于 `db.go:787`；职责：This is for internal access to the raw data bytes from the C cursor, use carefully, or not at all（第1章 §1.8）。（第1章）

- **DB.IsReadOnly**：`DB.IsReadOnly` 是 `DB` 的公开入口，定义于 `db.go:890`（第1章 §1.8）。（第1章）

- **DB.Path**：`DB.Path` 是 `DB` 的公开入口，定义于 `db.go:133`；职责：Path returns the path to currently open database file（第1章 §1.8）。（第1章）

- **DB.Stats**：`DB.Stats` 是 `DB` 的公开入口，定义于 `db.go:779`；职责：Stats retrieves ongoing performance stats for the database（第1章 §1.8）。（第1章）

- **DB.String**：`DB.String` 是 `DB` 的公开入口，定义于 `db.go:143`；职责：String returns the string representation of the database（第1章 §1.8）。（第1章）

- **DB.Sync**：`DB.Sync` 是 `DB` 的公开入口，定义于 `db.go:775`；职责：Sync executes fdatasync() against the database file handle（第1章 §1.8）。（第1章）

- **DB.Update**：`DB.Update` 是 `DB` 的公开入口，定义于 `db.go:581`；职责：Update executes a function within the context of a read-write managed transaction（第1章 §1.8）。（第1章）

- **DB.View**：`DB.View` 是 `DB` 的公开入口，定义于 `db.go:612`；职责：View executes a function within the context of a managed read-only transaction（第1章 §1.8）。（第1章）

- **DefaultAllocSize**：第1章涉及的常量 `DefaultAllocSize`，定义于 `db.go:36`，实现行 1 行（不含注释与空行）；源码未附注释，按声明为常量，1 行、0 个公开入口。（第1章）

- **DefaultFillPercent**：第2章涉及的常量 `DefaultFillPercent`，定义于 `bucket.go:33`，实现行 1 行（不含注释与空行）；源码注释：DefaultFillPercent is the percentage that split pages are filled。（第2章）

- **DefaultMaxBatchDelay**：第1章涉及的常量 `DefaultMaxBatchDelay`，定义于 `db.go:35`，实现行 1 行（不含注释与空行）；源码未附注释，按声明为常量，1 行、0 个公开入口。（第1章）

- **DefaultMaxBatchSize**：第1章涉及的常量 `DefaultMaxBatchSize`，定义于 `db.go:34`，实现行 1 行（不含注释与空行）；源码未附注释，按声明为常量，1 行、0 个公开入口。（第1章）

- **DefaultOptions**：第1章涉及的常量 `DefaultOptions`，定义于 `db.go:924`，实现行 4 行（不含注释与空行）；源码注释：DefaultOptions represent the options used if nil options are passed into Open()。（第1章）

- **DumpCommand**：第6章涉及的类型 `DumpCommand`，定义于 `cmd/bolt/main.go:290`，实现行 110 行（不含注释与空行），公开入口 3 个（如 `PrintPage`、`Run`、`Usage`）；源码注释：DumpCommand represents the "dump" command execution。（第6章）

- **DumpCommand.PrintPage**：`DumpCommand.PrintPage` 是 `DumpCommand` 的公开入口，定义于 `cmd/bolt/main.go:363`；职责：PrintPage prints a given page as hexadecimal（第6章 §6.8）。（第6章）

- **DumpCommand.Run**：`DumpCommand.Run` 是 `DumpCommand` 的公开入口，定义于 `cmd/bolt/main.go:306`；职责：Run executes the command（第6章 §6.8）。（第6章）

- **DumpCommand.Usage**：`DumpCommand.Usage` 是 `DumpCommand` 的公开入口，定义于 `cmd/bolt/main.go:408`；职责：Usage returns the help message（第6章 §6.8）。（第6章）

## E

- **elemRef**：第4章涉及的类型 `elemRef`，定义于 `cursor.go:380`，实现行 17 行（不含注释与空行）；源码注释：elemRef represents a reference to an element on a given page/node。（第1章、第2章、第3章、第4章、第5章、第6章）

- **ErrBucketExists**：第2章涉及的常量 `ErrBucketExists`，定义于 `errors.go:53`，实现行 1 行（不含注释与空行）；源码注释：ErrBucketExists is returned when creating a bucket that already exists。（第2章）

- **ErrBucketNameRequired**：第2章涉及的常量 `ErrBucketNameRequired`，定义于 `errors.go:56`，实现行 1 行（不含注释与空行）；源码注释：ErrBucketNameRequired is returned when creating a bucket with a blank name。（第2章）

- **ErrBucketNotFound**：第2章涉及的常量 `ErrBucketNotFound`，定义于 `errors.go:50`，实现行 1 行（不含注释与空行）；源码注释：ErrBucketNotFound is returned when trying to access a bucket that has not been created yet。（第2章）

- **ErrChecksum**：第2章涉及的常量 `ErrChecksum`，定义于 `errors.go:24`，实现行 1 行（不含注释与空行）；源码注释：ErrChecksum is returned when either meta page checksum does not match。（第1章、第2章）

- **ErrCorrupt**：第6章涉及的常量 `ErrCorrupt`，定义于 `cmd/bolt/main.go:43`，实现行 1 行（不含注释与空行）；源码注释：ErrCorrupt is returned when a checking a data file finds errors。（第6章）

- **ErrDatabaseNotOpen**：第2章涉及的常量 `ErrDatabaseNotOpen`，定义于 `errors.go:9`，实现行 1 行（不含注释与空行）；源码注释：ErrDatabaseNotOpen is returned when a DB instance is accessed before it is opened or after it is closed。（第1章、第2章）

- **ErrDatabaseOpen**：第2章涉及的常量 `ErrDatabaseOpen`，定义于 `errors.go:13`，实现行 1 行（不含注释与空行）；源码注释：ErrDatabaseOpen is returned when opening a database that is already open。（第2章）

- **ErrDatabaseReadOnly**：第2章涉及的常量 `ErrDatabaseReadOnly`，定义于 `errors.go:43`，实现行 1 行（不含注释与空行）；源码注释：ErrDatabaseReadOnly is returned when a mutating transaction is started on a read-only database。（第1章、第2章）

- **ErrFileNotFound**：第6章涉及的常量 `ErrFileNotFound`，定义于 `cmd/bolt/main.go:37`，实现行 1 行（不含注释与空行）；源码注释：ErrFileNotFound is returned when a Bolt database does not exist。（第6章）

- **ErrIncompatibleValue**：第2章涉及的常量 `ErrIncompatibleValue`，定义于 `errors.go:70`，实现行 1 行（不含注释与空行）；源码注释：ErrIncompatibleValue is returned when trying create or delete a bucket on an existing non-bucket key or when trying to create or delete a non-bucket key on an existing bucket key。（第2章、第4章）

- **ErrInvalid**：第2章涉及的常量 `ErrInvalid`，定义于 `errors.go:17`，实现行 1 行（不含注释与空行）；源码注释：ErrInvalid is returned when both meta pages on a database are invalid。（第1章、第2章）

- **ErrInvalidValue**：第6章涉及的常量 `ErrInvalidValue`，定义于 `cmd/bolt/main.go:40`，实现行 1 行（不含注释与空行）；源码注释：ErrInvalidValue is returned when a benchmark reads an unexpected value。（第6章）

- **ErrKeyRequired**：第2章涉及的常量 `ErrKeyRequired`，定义于 `errors.go:59`，实现行 1 行（不含注释与空行）；源码注释：ErrKeyRequired is returned when inserting a zero-length key。（第2章）

- **ErrKeyTooLarge**：第2章涉及的常量 `ErrKeyTooLarge`，定义于 `errors.go:62`，实现行 1 行（不含注释与空行）；源码注释：ErrKeyTooLarge is returned when inserting a key that is larger than MaxKeySize。（第2章）

- **ErrNonDivisibleBatchSize**：第6章涉及的常量 `ErrNonDivisibleBatchSize`，定义于 `cmd/bolt/main.go:47`，实现行 1 行（不含注释与空行）；源码注释：ErrNonDivisibleBatchSize is returned when the batch size can't be evenly divided by the iteration count。（第6章）

- **ErrPageIDRequired**：第6章涉及的常量 `ErrPageIDRequired`，定义于 `cmd/bolt/main.go:50`，实现行 1 行（不含注释与空行）；源码注释：ErrPageIDRequired is returned when a required page id is not specified。（第6章）

- **ErrPathRequired**：第6章涉及的常量 `ErrPathRequired`，定义于 `cmd/bolt/main.go:34`，实现行 1 行（不含注释与空行）；源码注释：ErrPathRequired is returned when the path to a Bolt database is not specified。（第6章）

- **ErrTxClosed**：第2章涉及的常量 `ErrTxClosed`，定义于 `errors.go:39`，实现行 1 行（不含注释与空行）；源码注释：ErrTxClosed is returned when committing or rolling back a transaction that has already been committed or rolled back。（第2章、第3章、第4章）

- **ErrTxNotWritable**：第2章涉及的常量 `ErrTxNotWritable`，定义于 `errors.go:35`，实现行 1 行（不含注释与空行）；源码注释：ErrTxNotWritable is returned when performing a write operation on a read-only transaction。（第2章、第3章、第4章）

- **ErrUnknownCommand**：第6章涉及的常量 `ErrUnknownCommand`，定义于 `cmd/bolt/main.go:31`，实现行 1 行（不含注释与空行）；源码注释：ErrUnknownCommand is returned when a CLI command is not specified。（第6章）

- **ErrUsage**：第6章涉及的常量 `ErrUsage`，定义于 `cmd/bolt/main.go:28`，实现行 1 行（不含注释与空行）；源码注释：ErrUsage is returned when a usage message was printed and the process should simply exit with an error。（第6章）

- **ErrValueTooLarge**：第2章涉及的常量 `ErrValueTooLarge`，定义于 `errors.go:65`，实现行 1 行（不含注释与空行）；源码注释：ErrValueTooLarge is returned when inserting a value that is larger than MaxValueSize。（第2章）

- **ErrVersionMismatch**：第2章涉及的单元 `ErrVersionMismatch`，定义于 `errors.go:21`，实现行 1 行（不含注释与空行）；源码注释：ErrVersionMismatch is returned when the data file was created with a different version of Bolt。（第1章）

## F

- **freelist**：第1章涉及的类型 `freelist`，定义于 `freelist.go:11`，实现行 201 行（不含注释与空行）；源码注释：freelist represents a list of all pages that are available for allocation。（第1章、第2章、第3章、第4章、第5章、第6章）

## I

- **IgnoreNoSync**：第1章涉及的常量 `IgnoreNoSync`，定义于 `db.go:30`，实现行 1 行（不含注释与空行）；源码注释：IgnoreNoSync specifies whether the NoSync field of a DB is ignored when syncing changes to a file。（第1章、第3章）

- **Info**：第1章涉及的类型 `Info`，定义于 `db.go:965`，实现行 4 行（不含注释与空行）；源码未附注释，按声明为类型，4 行、0 个公开入口。（第1章）

- **InfoCommand**：第6章涉及的类型 `InfoCommand`，定义于 `cmd/bolt/main.go:231`，实现行 44 行（不含注释与空行），公开入口 2 个（如 `Run`、`Usage`）；源码注释：InfoCommand represents the "info" command execution。（第6章）

- **InfoCommand.Run**：`InfoCommand.Run` 是 `InfoCommand` 的公开入口，定义于 `cmd/bolt/main.go:247`；职责：Run executes the command（第6章 §6.8）。（第6章）

- **InfoCommand.Usage**：`InfoCommand.Usage` 是 `InfoCommand` 的公开入口，定义于 `cmd/bolt/main.go:281`；职责：Usage returns the help message（第6章 §6.8）。（第6章）

- **inode**：第5章涉及的类型 `inode`，定义于 `node.go:597`，实现行 6 行（不含注释与空行）；源码注释：inode represents an internal node inside of a node。（第2章、第4章、第5章）

- **inodes**：第5章涉及的类型 `inodes`，定义于 `node.go:604`，实现行 1 行（不含注释与空行）；源码未附注释，按声明为类型，1 行、0 个公开入口。（第4章、第5章）

## L

- **leafPageElement**：第5章涉及的类型 `leafPageElement`，定义于 `page.go:110`，实现行 14 行（不含注释与空行）；源码注释：leafPageElement represents a node on a leaf page。（第5章）

## M

- **Main**：第6章涉及的类型 `Main`，定义于 `cmd/bolt/main.go:73`，实现行 58 行（不含注释与空行），公开入口 2 个（如 `Run`、`Usage`）；源码注释：Main represents the main program execution。（第1章、第6章）

- **Main.Run**：`Main.Run` 是 `Main` 的公开入口，定义于 `cmd/bolt/main.go:89`；职责：Run executes the program（第6章 §6.8）。（第6章）

- **Main.Usage**：`Main.Usage` 是 `Main` 的公开入口，定义于 `cmd/bolt/main.go:123`；职责：Usage returns the help message（第6章 §6.8）。（第6章）

- **MaxKeySize**：第2章涉及的常量 `MaxKeySize`，定义于 `bucket.go:11`，实现行 1 行（不含注释与空行）；源码注释：MaxKeySize is the maximum length of a key, in bytes。（第2章）

- **MaxValueSize**：第2章涉及的常量 `MaxValueSize`，定义于 `bucket.go:14`，实现行 1 行（不含注释与空行）；源码注释：MaxValueSize is the maximum length of a value, in bytes。（第2章）

- **meta**：第1章涉及的类型 `meta`，定义于 `db.go:970`，实现行 45 行（不含注释与空行）；源码未附注释，按声明为类型，45 行、0 个公开入口。（第1章、第3章、第6章）

## N

- **NewMain**：第6章涉及的函数 `NewMain`，定义于 `cmd/bolt/main.go:80`，实现行 7 行（不含注释与空行），公开入口 1 个（如 `NewMain`）；源码注释：NewMain returns a new instance of Main connect to the standard input/output。（第6章）

- **node**：第5章涉及的类型 `node`，定义于 `node.go:11`，实现行 495 行（不含注释与空行）；源码注释：node represents an in-memory, deserialized page。（第1章、第2章、第3章、第4章、第5章、第6章）

- **nodes**：第5章涉及的类型 `nodes`，定义于 `node.go:588`，实现行 4 行（不含注释与空行），公开入口 3 个（如 `Len`、`Less`、`Swap`）；源码未附注释，按声明为类型，4 行、3 个公开入口，对外入口包括 `Len`、`Less`、`Swap`。（第2章、第3章、第5章）

- **nodes.Len**：`nodes.Len` 是 `nodes` 的公开入口，定义于 `node.go:590`（第5章 §5.8）。（第5章）

- **nodes.Less**：`nodes.Less` 是 `nodes` 的公开入口，定义于 `node.go:592`（第5章 §5.8）。（第5章）

- **nodes.Swap**：`nodes.Swap` 是 `nodes` 的公开入口，定义于 `node.go:591`（第5章 §5.8）。（第5章）

## O

- **Open**：第1章涉及的函数 `Open`，定义于 `db.go:150`，实现行 92 行（不含注释与空行），公开入口 1 个（如 `Open`）；源码注释：Open creates and opens a database at the given path。（第1章、第6章）

- **Options**：第1章涉及的类型 `Options`，定义于 `db.go:895`，实现行 26 行（不含注释与空行）；源码注释：Options represents the options that can be set when opening a database。（第1章）

## P

- **page**：第5章涉及的类型 `page`，定义于 `page.go:30`，实现行 45 行（不含注释与空行）；源码未附注释，按声明为类型，45 行、0 个公开入口。（第1章、第2章、第3章、第4章、第5章、第6章）

- **page.Type**：`page.Type` 是 `page` 的公开入口，定义于 `cmd/bolt/main.go:1480`（第6章 §6.8）。（第6章）

- **PageCommand**：第6章涉及的类型 `PageCommand`，定义于 `cmd/bolt/main.go:417`，实现行 212 行（不含注释与空行），公开入口 7 个（如 `PrintBranch`、`PrintFreelist`、`PrintLeaf`、`PrintMeta`）；源码注释：PageCommand represents the "page" command execution。（第1章、第2章、第3章、第4章、第5章、第6章）

- **PageCommand.PrintBranch**：`PageCommand.PrintBranch` 是 `PageCommand` 的公开入口，定义于 `cmd/bolt/main.go:557`；职责：PrintBranch prints the data for a leaf page（第6章 §6.8）。（第6章）

- **PageCommand.PrintFreelist**：`PageCommand.PrintFreelist` 是 `PageCommand` 的公开入口，定义于 `cmd/bolt/main.go:583`；职责：PrintFreelist prints the data for a freelist page（第6章 §6.8）。（第6章）

- **PageCommand.PrintLeaf**：`PageCommand.PrintLeaf` 是 `PageCommand` 的公开入口，定义于 `cmd/bolt/main.go:520`；职责：PrintLeaf prints the data for a leaf page（第6章 §6.8）。（第6章）

- **PageCommand.PrintMeta**：`PageCommand.PrintMeta` 是 `PageCommand` 的公开入口，定义于 `cmd/bolt/main.go:505`；职责：PrintMeta prints the data from the meta page（第6章 §6.8）。（第6章）

- **PageCommand.PrintPage**：`PageCommand.PrintPage` 是 `PageCommand` 的公开入口，定义于 `cmd/bolt/main.go:600`；职责：PrintPage prints a given page as hexadecimal（第6章 §6.8）。（第6章）

- **PageCommand.Run**：`PageCommand.Run` 是 `PageCommand` 的公开入口，定义于 `cmd/bolt/main.go:433`；职责：Run executes the command（第6章 §6.8）。（第6章）

- **PageCommand.Usage**：`PageCommand.Usage` 是 `PageCommand` 的公开入口，定义于 `cmd/bolt/main.go:645`；职责：Usage returns the help message（第6章 §6.8）。（第6章）

- **PageError**：第6章涉及的类型 `PageError`，定义于 `cmd/bolt/main.go:1335`，实现行 7 行（不含注释与空行），公开入口 1 个（如 `Error`）；源码未附注释，按声明为类型，7 行、1 个公开入口，对外入口包括 `Error`。（第6章）

- **PageError.Error**：`PageError.Error` 是 `PageError` 的公开入口，定义于 `cmd/bolt/main.go:1340`（第6章 §6.8）。（第6章）

- **PageHeaderSize**：第6章涉及的常量 `PageHeaderSize`，定义于 `cmd/bolt/main.go:60`，实现行 1 行（不含注释与空行）；源码注释：PageHeaderSize represents the size of the bolt.page header。（第6章）

- **PageInfo**：第5章涉及的类型 `PageInfo`，定义于 `page.go:130`，实现行 6 行（不含注释与空行）；源码注释：PageInfo represents human readable information about a page。（第3章、第5章）

- **pages**：第5章涉及的类型 `pages`，定义于 `page.go:90`，实现行 4 行（不含注释与空行），公开入口 3 个（如 `Len`、`Less`、`Swap`）；源码未附注释，按声明为类型，4 行、3 个公开入口，对外入口包括 `Len`、`Less`、`Swap`。（第1章、第2章、第3章、第5章、第6章）

- **pages.Len**：`pages.Len` 是 `pages` 的公开入口，定义于 `page.go:92`（第5章 §5.8）。（第5章）

- **pages.Less**：`pages.Less` 是 `pages` 的公开入口，定义于 `page.go:94`（第5章 §5.8）。（第5章）

- **pages.Swap**：`pages.Swap` 是 `pages` 的公开入口，定义于 `page.go:93`（第5章 §5.8）。（第5章）

- **PagesCommand**：第6章涉及的类型 `PagesCommand`，定义于 `cmd/bolt/main.go:654`，实现行 79 行（不含注释与空行），公开入口 2 个（如 `Run`、`Usage`）；源码注释：PagesCommand represents the "pages" command execution。（第6章）

- **PagesCommand.Run**：`PagesCommand.Run` 是 `PagesCommand` 的公开入口，定义于 `cmd/bolt/main.go:670`；职责：Run executes the command（第6章 §6.8）。（第6章）

- **PagesCommand.Usage**：`PagesCommand.Usage` 是 `PagesCommand` 的公开入口，定义于 `cmd/bolt/main.go:733`；职责：Usage returns the help message（第6章 §6.8）。（第6章）

- **panicked**：第1章涉及的类型 `panicked`，定义于 `db.go:751`，实现行 9 行（不含注释与空行），公开入口 1 个（如 `Error`）；源码未附注释，按声明为类型，9 行、1 个公开入口，对外入口包括 `Error`。（第1章）

- **panicked.Error**：`panicked.Error` 是 `panicked` 的公开入口，定义于 `db.go:755`（第1章 §1.8）。（第1章）

- **pgid**：第5章涉及的类型 `pgid`，定义于 `page.go:28`，实现行 1 行（不含注释与空行）；源码未附注释，按声明为类型，1 行、0 个公开入口。（第1章、第2章、第3章、第4章、第5章、第6章）

- **pgids**：第5章涉及的类型 `pgids`，定义于 `page.go:137`，实现行 16 行（不含注释与空行），公开入口 3 个（如 `Len`、`Less`、`Swap`）；源码未附注释，按声明为类型，16 行、3 个公开入口，对外入口包括 `Len`、`Less`、`Swap`。（第1章、第5章）

- **pgids.Len**：`pgids.Len` 是 `pgids` 的公开入口，定义于 `page.go:139`（第5章 §5.8）。（第5章）

- **pgids.Less**：`pgids.Less` 是 `pgids` 的公开入口，定义于 `page.go:141`（第5章 §5.8）。（第5章）

- **pgids.Swap**：`pgids.Swap` 是 `pgids` 的公开入口，定义于 `page.go:140`（第5章 §5.8）。（第5章）

## R

- **ReadPage**：第6章涉及的函数 `ReadPage`，定义于 `cmd/bolt/main.go:1359`，实现行 37 行（不含注释与空行），公开入口 1 个（如 `ReadPage`）；源码注释：ReadPage reads page info & full page data from a path。（第6章）

- **ReadPageSize**：第6章涉及的函数 `ReadPageSize`，定义于 `cmd/bolt/main.go:1399`，实现行 18 行（不含注释与空行），公开入口 1 个（如 `ReadPageSize`）；源码注释：ReadPageSize reads page size a path。（第6章）

## S

- **Stats**：第1章涉及的类型 `Stats`，定义于 `db.go:930`，实现行 29 行（不含注释与空行），公开入口 1 个（如 `Sub`）；源码注释：Stats represents statistics about the database。（第1章、第2章、第3章）

- **Stats.Sub**：`Stats.Sub` 是 `Stats` 的公开入口，定义于 `db.go:947`；职责：Sub calculates and returns the difference between two sets of database stats（第1章 §1.8）。（第1章）

- **StatsCommand**：第6章涉及的类型 `StatsCommand`，定义于 `cmd/bolt/main.go:748`，实现行 120 行（不含注释与空行），公开入口 2 个（如 `Run`、`Usage`）；源码注释：StatsCommand represents the "stats" command execution。（第6章）

- **StatsCommand.Run**：`StatsCommand.Run` 是 `StatsCommand` 的公开入口，定义于 `cmd/bolt/main.go:764`；职责：Run executes the command（第6章 §6.8）。（第6章）

- **StatsCommand.Usage**：`StatsCommand.Usage` 是 `StatsCommand` 的公开入口，定义于 `cmd/bolt/main.go:847`；职责：Usage returns the help message（第6章 §6.8）。（第6章）

## T

- **Tx**：第3章涉及的类型 `Tx`，定义于 `tx.go:24`，实现行 517 行（不含注释与空行），公开入口 19 个（如 `Bucket`、`Check`、`Commit`、`Copy`）；源码注释：Tx represents a read-only or read/write transaction on the database。（第1章、第2章、第3章、第4章、第5章、第6章）

- **Tx.Bucket**：`Tx.Bucket` 是 `Tx` 的公开入口，定义于 `tx.go:100`；职责：Bucket retrieves a bucket by name（第3章 §3.8）。（第3章）

- **Tx.Check**：`Tx.Check` 是 `Tx` 的公开入口，定义于 `tx.go:377`；职责：Check performs several consistency checks on the database for this transaction（第3章 §3.8）。（第1章、第3章）

- **Tx.Commit**：`Tx.Commit` 是 `Tx` 的公开入口，定义于 `tx.go:144`；职责：Commit writes all changes to disk and updates the meta page（第3章 §3.8）。（第3章）

- **Tx.Copy**：`Tx.Copy` 是 `Tx` 的公开入口，定义于 `tx.go:297`；职责：Copy writes the entire database to a writer（第3章 §3.8）。（第3章）

- **Tx.CopyFile**：`Tx.CopyFile` 是 `Tx` 的公开入口，定义于 `tx.go:355`；职责：CopyFile copies the entire database to file at the given path（第3章 §3.8）。（第3章）

- **Tx.CreateBucket**：`Tx.CreateBucket` 是 `Tx` 的公开入口，定义于 `tx.go:107`；职责：CreateBucket creates a new bucket（第3章 §3.8）。（第3章）

- **Tx.CreateBucketIfNotExists**：`Tx.CreateBucketIfNotExists` 是 `Tx` 的公开入口，定义于 `tx.go:114`；职责：CreateBucketIfNotExists creates a new bucket if it doesn't already exist（第3章 §3.8）。（第3章）

- **Tx.Cursor**：`Tx.Cursor` 是 `Tx` 的公开入口，定义于 `tx.go:88`；职责：Cursor creates a cursor associated with the root bucket（第3章 §3.8）。（第3章）

- **Tx.DB**：`Tx.DB` 是 `Tx` 的公开入口，定义于 `tx.go:70`；职责：DB returns a reference to the database that created the transaction（第3章 §3.8）。（第3章）

- **Tx.DeleteBucket**：`Tx.DeleteBucket` 是 `Tx` 的公开入口，定义于 `tx.go:120`；职责：DeleteBucket deletes a bucket（第3章 §3.8）。（第3章）

- **Tx.ForEach**：`Tx.ForEach` 是 `Tx` 的公开入口，定义于 `tx.go:127`；职责：ForEach executes a function for each bucket in the root（第3章 §3.8）。（第3章）

- **Tx.ID**：`Tx.ID` 是 `Tx` 的公开入口，定义于 `tx.go:65`；职责：ID returns the transaction id（第3章 §3.8）。（第3章）

- **Tx.OnCommit**：`Tx.OnCommit` 是 `Tx` 的公开入口，定义于 `tx.go:137`；职责：OnCommit adds a handler function to be executed after the transaction successfully commits（第3章 §3.8）。（第3章）

- **Tx.Page**：`Tx.Page` 是 `Tx` 的公开入口，定义于 `tx.go:601`；职责：Page returns page information for a given page number（第3章 §3.8）。（第3章）

- **Tx.Rollback**：`Tx.Rollback` 是 `Tx` 的公开入口，定义于 `tx.go:240`；职责：Rollback closes the transaction and ignores all previous updates（第3章 §3.8）。（第3章）

- **Tx.Size**：`Tx.Size` 是 `Tx` 的公开入口，定义于 `tx.go:75`；职责：Size returns current database size in bytes as seen by this transaction（第3章 §3.8）。（第3章）

- **Tx.Stats**：`Tx.Stats` 是 `Tx` 的公开入口，定义于 `tx.go:93`；职责：Stats retrieves a copy of the current transaction statistics（第3章 §3.8）。（第3章）

- **Tx.Writable**：`Tx.Writable` 是 `Tx` 的公开入口，定义于 `tx.go:80`；职责：Writable returns whether the transaction can perform write operations（第3章 §3.8）。（第3章）

- **Tx.WriteTo**：`Tx.WriteTo` 是 `Tx` 的公开入口，定义于 `tx.go:304`；职责：WriteTo writes the entire database to a writer（第3章 §3.8）。（第3章）

- **txid**：第3章涉及的类型 `txid`，定义于 `tx.go:14`，实现行 1 行（不含注释与空行）；源码注释：txid represents the internal transaction identifier。（第1章、第3章）

- **TxStats**：第3章涉及的类型 `TxStats`，定义于 `tx.go:627`，实现行 55 行（不含注释与空行），公开入口 1 个（如 `Sub`）；源码注释：TxStats represents statistics about the actions performed by the transaction。（第1章、第2章、第3章、第4章、第5章、第6章）

- **TxStats.Sub**：`TxStats.Sub` 是 `TxStats` 的公开入口，定义于 `tx.go:671`；职责：Sub calculates and returns the difference between two sets of transaction stats（第3章 §3.8）。（第1章、第3章）
<!-- auto-glossary:end -->
