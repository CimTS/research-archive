; benchmark generated from python API
(set-info :status unknown)
(declare-fun alloc_start () Int)
(declare-fun alloc_size () Int)
(declare-fun common_offset () Int)
(declare-fun basis_element_index () Int)
(assert
 (>= alloc_start 0))
(assert
 (>= alloc_size 8))
(assert
 (<= alloc_size 9223372036854775807))
(assert
 (<= (+ alloc_start alloc_size) 18446744073709551616))
(assert
 (>= common_offset 0))
(assert
 (<= common_offset alloc_size))
(assert
 (< (+ alloc_start common_offset) 18446744073709551616))
(assert
 (>= basis_element_index (- 2147483648)))
(assert
 (let ((?x78 (+ basis_element_index 32)))
 (<= ?x78 2147483647)))
(assert
 (let ((?x107 (+ common_offset (* 8 (+ basis_element_index 32)))))
 (>= ?x107 0)))
(assert
 (<= (+ (+ common_offset (* 8 (+ basis_element_index 32))) 8) alloc_size))
(assert
 (let ((?x105 (* 8 basis_element_index)))
(let ((?x4113 (+ common_offset ?x105)))
(< ?x4113 0))))
(check-sat)
