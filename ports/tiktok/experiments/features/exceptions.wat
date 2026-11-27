(module
    (tag $failure (param i32))
    (func (export "run") (result i32)
        (try (result i32)
            (do
                (throw $failure (i32.const 42)))
            (catch $failure
                (pop i32)))))
