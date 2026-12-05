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
 (let ((?x105 (* 8 basis_element_index)))
 (let ((?x4113 (+ common_offset ?x105)))
 (>= ?x4113 0))))
(assert
 (<= (+ (+ common_offset (* 8 basis_element_index)) 8) alloc_size))
(assert
 (let ((?x107 (+ common_offset (* 8 (+ basis_element_index 32)))))
 (>= ?x107 0)))
(assert
 (<= (+ (+ common_offset (* 8 (+ basis_element_index 32))) 8) alloc_size))
(assert
 (let ((?x205 (+ alloc_start (+ (+ common_offset (* 8 (+ basis_element_index 32))) 4))))
(let ((?x105 (* 8 basis_element_index)))
(let ((?x4113 (+ common_offset ?x105)))
(let ((?x1891 (+ ?x4113 256)))
(let (($x1889 (>= ?x4113 0)))
(let (($x1866 (and (>= (+ alloc_start ?x1891) 0) (< (+ alloc_start ?x1891) 18446744073709551616))))
(let (($x95 (and (>= (+ alloc_start ?x4113) 0) (< (+ alloc_start ?x4113) 18446744073709551616))))
(let (($x1868 (and $x95 $x1866 (= ?x1891 (+ common_offset (* 8 (+ basis_element_index 32)))) $x1889 (<= ?x4113 alloc_size) (>= ?x1891 0) (<= ?x1891 alloc_size) (>= ?x105 (- 9223372036854775808)) (<= ?x105 9223372036854775807) (>= (* (+ basis_element_index 32) 8) (- 9223372036854775808)) (<= (* (+ basis_element_index 32) 8) 9223372036854775807) (and (>= ?x205 0) (< ?x205 18446744073709551616)))))
(not $x1868))))))))))
(check-sat)
